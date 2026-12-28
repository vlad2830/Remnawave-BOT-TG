import logging
from typing import Any

import httpx

from config import settings

logger = logging.getLogger(__name__)


class RemnawaveAPI:
    def __init__(self):
        self.base_url = settings.REMNAWAVE_BASE_URL.rstrip("/")
        self.headers = {
            "Authorization": f"Bearer {settings.REMNAWAVE_TOKEN}",
            "Content-Type": "application/json",
        }

    async def _request(self, method: str, path: str, **kwargs) -> dict[str, Any] | list | None:
        url = f"{self.base_url}{path}"
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.request(method, url, headers=self.headers, **kwargs)
                if response.status_code in (200, 201, 204):
                    if response.status_code == 204 or not response.content:
                        return {"ok": True}
                    return response.json()
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"API error {e.response.status_code}: {e.response.text[:400]}")
                return None
            except Exception as e:
                logger.error(f"Request failed: {e}")
                return None

    def _find_user_in_data(self, data: Any, telegram_id: int) -> dict | None:
        telegram_id = int(telegram_id)

        def match(u: dict) -> bool:
            tid = u.get("telegramId") or u.get("telegram_id") or u.get("telegramID")
            if tid is None:
                return False
            try:
                return int(tid) == telegram_id
            except (TypeError, ValueError):
                return str(tid) == str(telegram_id)

        if data is None:
            return None
        if isinstance(data, list):
            for u in data:
                if isinstance(u, dict) and match(u):
                    return u
            return None
        if not isinstance(data, dict):
            return None
        for key in ("users", "data", "items", "result", "response"):
            if key in data:
                val = data[key]
                if isinstance(val, list):
                    for u in val:
                        if isinstance(u, dict) and match(u):
                            return u
                elif isinstance(val, dict) and match(val):
                    return val
        if match(data):
            return data
        return None

    async def get_user_by_telegram_id(self, telegram_id: int) -> dict | None:
        telegram_id = int(telegram_id)

        data = await self._request(
            "GET", "/api/users/stream", params={"telegramId": str(telegram_id)}
        )
        user = self._find_user_in_data(data, telegram_id)
        if user:
            logger.info(f"Found user: {user.get('username')} (tg={telegram_id})")
            return user

        data = await self._request("GET", f"/api/users/by-telegram-id/{telegram_id}")
        user = self._find_user_in_data(data, telegram_id)
        if user:
            logger.info(f"Found user via /by-telegram-id: {user.get('username')}")
            return user

        data = await self._request("GET", "/api/users", params={"telegramId": str(telegram_id)})
        user = self._find_user_in_data(data, telegram_id)
        if user:
            return user

        data = await self._request("GET", "/api/users")
        return self._find_user_in_data(data, telegram_id)

    def _extract_list(self, data: Any) -> list:
        if data is None:
            return []
        if isinstance(data, list):
            return data
        if not isinstance(data, dict):
            return []
        for key in ("devices", "hwidUserDevices", "hwidDevices", "data", "items", "response", "result"):
            if key in data and isinstance(data[key], list):
                return data[key]
        for key in ("response", "data", "result"):
            if key in data and isinstance(data[key], dict):
                nested = self._extract_list(data[key])
                if nested:
                    return nested
        if any(k in data for k in ("hwid", "deviceName", "platform", "userAgent")):
            return [data]
        return []

    async def get_user_hwid_devices(self, user_uuid: str) -> list:
        paths = [
            f"/api/hwid/devices/{user_uuid}",
            f"/api/hwid-user-devices/{user_uuid}",
            f"/api/users/{user_uuid}/hwid-devices",
        ]
        for path in paths:
            data = await self._request("GET", path)
            if data is None:
                continue
            devices = self._extract_list(data)
            if devices:
                logger.info(f"HWID found {len(devices)} device(s)")
                return devices
        return []

    async def delete_hwid_device(self, device: dict, user_uuid: str | None = None) -> bool:
        """
        Удалить одно устройство.
        Приоритет: hwid (уникальный) → uuid устройства.
        """
        device_uuid = device.get("uuid") or device.get("id")
        hwid = device.get("hwid")
        user_id = device.get("userId") or device.get("user_id") or user_uuid

        # Самый надёжный вариант по докам Remnawave
        payloads = []
        if hwid:
            payloads.append({"hwid": hwid})
            if user_uuid:
                payloads.append({"hwid": hwid, "userUuid": user_uuid})
            if user_id:
                payloads.append({"hwid": hwid, "userId": user_id})
        if device_uuid:
            payloads.append({"uuid": str(device_uuid)})
            payloads.append({"deviceUuid": str(device_uuid)})

        for body in payloads:
            result = await self._request("POST", "/api/hwid/devices/delete", json=body)
            if result is not None:
                logger.info(f"Deleted device OK body={body}")
                return True

        if device_uuid:
            result = await self._request("DELETE", f"/api/hwid/devices/{device_uuid}")
            if result is not None:
                logger.info(f"Deleted via DELETE /{device_uuid}")
                return True
            if hwid:
                result = await self._request("DELETE", f"/api/hwid/devices/{hwid}")
                if result is not None:
                    return True

        logger.error(f"Failed to delete device hwid={hwid} uuid={device_uuid}")
        return False

    async def delete_all_hwid_devices(self, user_uuid: str) -> bool:
        """Удалить все устройства пользователя."""
        payloads = [
            {"userUuid": user_uuid},
            {"userId": user_uuid},
            {"uuid": user_uuid},
        ]
        for body in payloads:
            result = await self._request("POST", "/api/hwid/devices/delete-all", json=body)
            if result is not None:
                logger.info(f"All devices deleted for {user_uuid}")
                return True
        # fallback: удаляем по одному
        devices = await self.get_user_hwid_devices(user_uuid)
        ok = True
        for dev in devices:
            if not await self.delete_hwid_device(dev, user_uuid):
                ok = False
        return ok

    async def get_subscription_info(self, user: dict | None) -> dict:
        if not isinstance(user, dict):
            user = {}
        status = user.get("status") or user.get("userStatus") or "UNKNOWN"
        expire_at = (
            user.get("expireAt")
            or user.get("expire_at")
            or user.get("subscriptionExpiresAt")
            or user.get("expiresAt")
        )
        short_uuid = user.get("shortUuid") or user.get("short_uuid") or user.get("uuid")
        username = user.get("username") or user.get("name") or "—"
        traffic_obj = user.get("userTraffic") or {}
        traffic_used = (
            traffic_obj.get("usedTrafficBytes")
            or user.get("usedTrafficBytes")
            or 0
        )
        traffic_limit = user.get("trafficLimitBytes") or user.get("data_limit") or 0
        sub_url = (
            user.get("subscriptionUrl")
            or user.get("subscription_url")
            or user.get("subUrl")
        )
        if not sub_url and short_uuid:
            sub_url = f"{self.base_url}/api/sub/{short_uuid}"
        return {
            "status": str(status).upper(),
            "expire_at": expire_at,
            "short_uuid": short_uuid,
            "username": username,
            "traffic_used": traffic_used,
            "traffic_limit": traffic_limit,
            "subscription_url": sub_url,
            "raw": user,
        }


api = RemnawaveAPI()
