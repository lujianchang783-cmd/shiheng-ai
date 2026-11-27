# 食衡 AI｜智能饮食与体重管理 App（MVP）

一个可在电脑和手机浏览器运行的中文响应式 Web App 原型。当前实现：

- 身高、体重、年龄、性别、活动水平、体重目标等个人档案
- BMI、Harris–Benedict BMR、TDEE、每日热量目标与计划热量缺口
- 蛋白质、脂肪、碳水目标和每日摄入进度
- 拍照/相册选图、图片预览、AI 食物识别接口、识别结果编辑确认
- 食物搜索与手动录入、记录修改与删除
- AI 助手接口；涉及饮食记录的修改会先生成待确认操作
- 体重记录、近期记录概览、本地数据保存与 JSON 导出

## 启动方式

需要 Python 3.10 或更高版本。

```bash
# 进入项目目录
python -m venv .venv

# Windows
.venv\\Scripts\\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

复制 `.env.example` 为 `.env`，把自己的 API Key 填入 `OPENAI_API_KEY`。后端会自动读取 `.env`，然后运行：

```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

也可以在 Windows 双击 `start_windows.bat`，或在 macOS/Linux 运行 `./start_mac_linux.sh`。

浏览器打开 http://127.0.0.1:8000 。手机体验时，手机与电脑需处于同一局域网，并使用电脑局域网 IP 访问；摄像头权限通常要求 HTTPS 或 localhost。

## 重要说明

1. 未配置 API Key 时，个人资料、计算、手动录入、记录编辑和本地数据保存仍可使用；真实照片识别与云端 AI 助手会提示尚未配置。
2. 图片中的份量只能估算，单张照片缺少尺度和深度信息。请在保存前检查食物名称与克重，低置信度项目尤其需要复核。
3. 内置食物列表只是界面演示用的少量示例数据，并非完整《中国食物成分表》数据库。正式上线应接入有合法使用授权、可追溯版本的营养数据库，并按地区、品牌、烹饪方法校准。
4. 当前用户档案、体重和饮食日志存储在当前浏览器的 localStorage，不含账号体系和云端同步。清理浏览器数据会导致记录丢失。正式上线前必须加入登录鉴权、用户数据隔离、数据库备份、删除/导出机制、HTTPS、密钥管理、隐私告知与合规评估。
5. BMI、BMR、TDEE 和宏量营养素目标均为估算工具，不是诊断或个体化医疗建议。孕期、哺乳期、未成年人、慢性病或饮食失调相关情况应先咨询合格专业人士。

## 技术说明

- 前端：原生 HTML / CSS / JavaScript，避免构建步骤，适合快速试用和二次开发。
- 后端：FastAPI。
- 多模态能力：OpenAI Responses API 图片输入 + Structured Outputs，输出结构化食物清单。
- 数据：原型使用浏览器 localStorage；生产版本建议 PostgreSQL/MySQL。

## 下一阶段可扩展

账号与云同步、授权食物成分数据库、食物识别评测集、体脂/腰围/围度趋势、运动消耗记录、餐单计划、推送提醒、管理员食物库维护和审计日志。
