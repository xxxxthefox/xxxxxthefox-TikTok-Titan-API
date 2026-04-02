import httpx
import re
import json
import random
import uvicorn
from fastapi import FastAPI, HTTPException
from fake_useragent import UserAgent
from fastapi.middleware.cors import CORSMiddleware

# 1. إعداد السيرفر
app = FastAPI(title="TikTok OSINT Ultimate API")

# تفعيل CORS للسماح بالطلبات من أي مكان (متصفحات، ألعاب، إلخ)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

ua = UserAgent()

class TikTokEngine:
    def __init__(self):
        self.developer = "@xxxxxthefox"

    def get_headers(self):
        """توليد هوية عشوائية كاملة لتجنب الحظر"""
        languages = ["en-US,en;q=0.9", "ar-SA,ar;q=0.8", "en-GB,en;q=0.7"]
        return {
            "User-Agent": ua.random,
            "Accept-Language": random.choice(languages),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Referer": "https://www.google.com/",
            "Connection": "keep-alive",
            "Cache-Control": "max-age=0",
        }

    async def get_user_data(self, username: str):
        username = username.strip().replace("@", "")
        url = f"https://www.tiktok.com/@{username}"
        
        async with httpx.AsyncClient(headers=self.get_headers(), timeout=20.0, follow_redirects=True) as client:
            try:
                response = await client.get(url)
                
                if response.status_code == 404:
                    return {"status": "error", "message": "User not found (404)"}
                if response.status_code == 429:
                    return {"status": "error", "message": "Rate limited by TikTok"}

                html = response.text
                # البحث عن بيانات الـ JSON في الصفحة
                match = re.search(r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">(.*?)</script>', html)
                
                if not match:
                    return {"status": "error", "message": "Security Shield Triggered (No JSON found)"}

                raw_data = json.loads(match.group(1))
                user_info = raw_data.get('__DEFAULT_SCOPE__', {}).get('webapp.user-detail', {})
                
                if not user_info or 'userInfo' not in user_info:
                    return {"status": "error", "message": "Empty profile or private account"}

                user = user_info['userInfo']['user']
                stats = user_info['userInfo']['stats']

                return {
                    "status": "success",
                    "developer": self.developer,
                    "account_info": {
                        "id": user.get('id'),
                        "nickname": user.get('nickname'),
                        "username": user.get('uniqueId'),
                        "verified": user.get('verified'),
                        "signature": user.get('signature', 'No Bio'),
                        "avatar": user.get('avatarLarger')
                    },
                    "statistics": {
                        "followers": stats.get('followerCount'),
                        "following": stats.get('followingCount'),
                        "hearts": stats.get('heartCount'),
                        "videos": stats.get('videoCount')
                    }
                }
            except Exception as e:
                return {"status": "error", "message": str(e)}

engine = TikTokEngine()

# المسار الخاص بطلب البيانات
@app.get("/scan/{username}")
async def scan_endpoint(username: str):
    data = await engine.get_user_data(username)
    if data["status"] == "error":
        raise HTTPException(status_code=400, detail=data["message"])
    return data

if __name__ == "__main__":
    # تشغيل السيرفر على المنفذ 8000
    uvicorn.run(app, host="0.0.0.0", port=8000)
