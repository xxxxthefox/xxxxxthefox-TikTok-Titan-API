import time
import random
import string
import struct
import hashlib
import base64
import re
import json
import httpx # أسرع بـ 10 أضعاف من requests في الـ API
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional, Dict, Any

app = FastAPI(title="xxxxxthefox TikTok API")

# تفعيل CORS للسماح بالطلب من Luau/Roblox أو أي موقع
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# إعدادات البصمة الرقمية
UA_LIST = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
]

def _get_xbogus(url_path: str, ua: str) -> str:
    """توليد توقيع X-Bogus متوافق مع نسخة 2026"""
    try:
        tt_map = "Dkdpgh4ZKNfvE6eb9d0lg+Cwxm21ysJHoOITBiUcMef/5Xrkqj7FPGunSWAtgQz-="
        std_map = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="
        
        # بصمة ثابتة متطورة
        payload = [0, 1, 12, 0, 0, 0, 0, 0, 0, 0, 0, random.randint(0, 255), 6, 64, 0, 1, 64, 20, 0]
        payload += list(struct.pack(">I", int(time.time())))
        payload += list(hashlib.md5(url_path.encode()).digest()[:4])
        payload += list(hashlib.md5(ua.encode()).digest()[:4])
        payload.append(sum(payload) % 256)
        
        # تشفير RC4 مبسط للـ API
        def rc4(key, data):
            S = list(range(256))
            j = 0
            for i in range(256):
                j = (j + S[i] + key[i % len(key)]) % 256
                S[i], S[j] = S[j], S[i]
            i = j = 0
            res = []
            for b in data:
                i = (i + 1) % 256
                j = (j + S[i]) % 256
                S[i], S[j] = S[j], S[i]
                res.append(b ^ S[(S[i] + S[j]) % 256])
            return bytes(res)

        encrypted = rc4(b"yqyvpxiezxmognrtjmftzrwtmdmu", bytes(payload))
        b64 = base64.b64encode(encrypted).decode()
        return "".join(tt_map[std_map.index(c)] if c in std_map else c for c in b64)
    except: return ""

async def fetch_profile_details(username: str, client: httpx.AsyncClient):
    """جلب بيانات الحساب المأخوذ بالكامل"""
    url = f"https://www.tiktok.com/@{username}"
    headers = {"User-Agent": random.choice(UA_LIST)}
    
    try:
        resp = await client.get(url, headers=headers, timeout=5)
        # البحث عن بيانات الـ JSON داخل الصفحة (أقوى من الـ Regex العادي)
        meta_data = re.search(r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">(.*?)</script>', resp.text)
        
        if meta_data:
            data = json.loads(meta_data.group(1))
            user_info = data["__DEFAULT_SCOPE__"]["webapp.user-detail"]["userInfo"]["user"]
            stats = data["__DEFAULT_SCOPE__"]["webapp.user-detail"]["userInfo"]["stats"]
            
            return {
                "nickname": user_info.get("nickname"),
                "avatar": user_info.get("avatarLarger"),
                "verified": user_info.get("verified"),
                "followers": stats.get("followerCount"),
                "following": stats.get("followingCount"),
                "likes": stats.get("heartCount"),
                "videos": stats.get("videoCount"),
                "bio": user_info.get("signature")
            }
    except: pass
    return None

@app.get("/api/v1/check")
async def check_user(username: str = Query(..., min_length=2, max_length=30)):
    username = username.strip().replace("@", "")
    ua = random.choice(UA_LIST)
    
    async with httpx.AsyncClient(headers={"User-Agent": ua}) as client:
        # 1. فحص التوفر عبر الـ API الداخلي
        query = {
            "unique_id": username,
            "aid": "1988",
            "device_platform": "web_pc",
            "msToken": "".join(random.choices(string.ascii_letters, k=110))
        }
        path = f"/api/uniqueid/check/?{httpx.QueryParams(query)}"
        xbogus = _get_xbogus(path, ua)
        api_url = f"https://www.tiktok.com{path}&X-Bogus={xbogus}"

        try:
            res = await client.get(api_url, timeout=10)
            data = res.json()
            status_code = data.get("status_code")
            is_valid = data.get("is_valid")

            # الحالة: متاح
            if status_code == 0 and is_valid:
                return {"status": "AVAILABLE", "code": 1, "username": username}

            # الحالة: مأخوذ (نجلب التفاصيل)
            details = await fetch_profile_details(username, client)
            if details:
                return {"status": "TAKEN", "code": 2, "username": username, "details": details}

            # الحالة: محظور أو نظامي
            return {"status": "BANNED/RESERVED", "code": 3, "username": username}

        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    # تشغيل السيرفر
    uvicorn.run(app, host="0.0.0.0", port=8000)
