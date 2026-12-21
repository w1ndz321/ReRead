# ReRead 个人库

这是独立的本地论文库。收到导入论文、做卡片、精译、重读或调整阅读偏好的请求时，先读 [.agents/skills/reread/SKILL.md](.agents/skills/reread/SKILL.md)。优先使用这个文件夹里的程序、稿件和提示词。

首次建库时，在包含 library.json 的目录按 [README.md](README.md) 创建虚拟环境，安装基础依赖，运行 `python reread.py validate`，再用 `python reread.py serve` 启动书架并检查本机地址可用。默认端口被其他程序占用时用 --port 换一个可用端口，不停止其他服务。首次精译时再安装排版组件。已有个人库直接复用，不重新解压覆盖。

使用者希望你直接完成阅读、填写、核对和预览。按本次请求选择产物，未指定时采用 library.json 的默认方式。只讨论、查找或举例时无需收录。遵循用户的文件范围，保留原文和已做好的其他成果。未经明确要求不发布、不推送、不把 PDF 发给额外服务。
