食衡 AI 统一修复包（本地检查版）

文件：
- index.html：前端
- app.py：FastAPI 后端
- requirements.txt：Python 依赖

Render 配置保持：
Build Command: pip install -r requirements.txt
Start Command: uvicorn app:app --host 0.0.0.0 --port $PORT

环境变量沿用现有设置：
ARK_API_KEY（只放在 Render Environment，不要写入文件或 GitHub）
ARK_MODEL
ARK_BASE_URL

本次改动：
1. 聊天云端失败时明确标注“本地备用回答”，不再伪装成云端 AI 正常回答。
2. 聊天请求互斥、65 秒前端超时；后端 SDK 55 秒超时与一次重试。
3. 图片浏览器端压缩至最长边 1600px、JPEG 质量约 84%，后端限制读取 12MB 并核对文件签名。
4. 图片识别同步模型调用移入线程，避免阻塞 FastAPI 事件循环。
5. 后端记录模型调用耗时及异常类型，不向用户返回原始异常详情。
6. API 进程内按 IP 做基础频率限制：聊天 12 次/分钟，图片识别 5 次/分钟。
7. 修复首页食物名称 HTML 转义、照片返回保留已选照片、历史日期保存、手动营养字段单位说明。
8. 保留增肌减脂页面、原有导航、手机拍照/相册入口及本地存储键。

安全限制：
- 当前频率限制是单进程内存实现；Render 多实例/多 worker 时不共享，重启会清空。它是基础防护，不等同于用户身份验证或可靠的全局限流。
- 前端压缩需要浏览器支持 createImageBitmap；不支持时回退上传原文件，后端仍执行 12MB 限制和格式签名校验。
- HEIC/HEIF 暂不保证支持；请转换为 JPG/PNG/WEBP 后上传。
- 本地静态/模拟检查不等于已使用真实豆包 API 验证。部署后需通过 Render Logs 查看 chat/meal analysis model_call_ms 记录，并用真实照片测试。

部署前请先备份 GitHub main 当前版本。不要将 ARK_API_KEY 放进仓库。
