# 读取 .env 里的 AI 配置（密钥只放在本地 .env 中，不写进代码，也不上传 GitHub）
import os

from dotenv import load_dotenv

# 自动读取同目录下的 .env 文件，将其中的键值对加载到环境变量中
load_dotenv()

# 大模型平台 API 密钥
AI_API_KEY = os.getenv("AI_API_KEY", "")

# 大模型接口基础地址（兼容 OpenAI 协议）
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://api.deepseek.com")

# 要调用的大模型名称（Model ID）
AI_MODEL = os.getenv("AI_MODEL", "deepseek-chat")
