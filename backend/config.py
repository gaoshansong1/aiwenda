"""读取 .env 里的 AI 配置。密钥只放在 .env，不写进代码，也不上传 GitHub。"""
import os

from dotenv import load_dotenv

load_dotenv()  # 自动读取同目录下的 .env 文件

AI_API_KEY = os.getenv("AI_API_KEY", "")
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://api.deepseek.com")
AI_MODEL = os.getenv("AI_MODEL", "deepseek-chat")
