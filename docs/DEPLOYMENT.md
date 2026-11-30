# PATHOS 本地验收与部署交接 · 2026-11-05

当前交付为M1—M4首版及M5界面/本机验收检查点。没有执行服务器上传、镜像发布、域名绑定、TLS配置或公网部署。完整未完成清单见MASTER_EXECUTION_PLAN.md与PREDEPLOY.json。

## Windows本地运行

现有E盘环境：`pwsh -NoProfile -File E:/AI-Platform/PATHOS/scripts/Start-PATHOS.ps1 -ProductionPreview`。
脚本复用本项目PostgreSQL运行时和E盘Python虚拟环境，执行Alembic与幂等种子，启动回环API8011、Vite5178、周期同步进程及生产预览5180。新增依赖/缓存/数据继续放E盘。它不安装缺失软件、不修改其他项目服务、不发布公网。
生产构建单独执行：在frontend运行`npm ci`、`npm run build`。依赖安装前应将npm缓存设置为E盘；当前依赖已安装，可直接构建。prebuild使用Node内置zlib产生GLB gzip副本，解压后字节不变；原始12.3MB模型在gzip协商下传输7.6MB。本机预览与Nginx配置均支持，Nginx容器实际行为尚未验证。
预览单独启动：在backend运行`.venv/Scripts/python.exe -m uvicorn app.preview:app --host 127.0.0.1 --port 5180`。

## 已通过的本地检查

- 后端38项、前端11项，零跳过；保留Starlette兼容性弃用提示。TypeScript和Vite构建通过，MapLibre/Three包体积警告保留。
- 运行中的生产预览HTTP28项正向与5项拒绝访问检查通过，含数据库、公共地图接口、模型字节/MIME、疾病图片、私有档案/历史及401/404。
- 浏览器实际验证人体五层路径、五种疾病图片、显微ROI21候选/整图305候选、刷新恢复、原像素显示、档案筛选/返回显微、曲线键盘读取；1440×900、1920×1080、390px已检查。并非全部浏览器兼容性或长时性能认证。
- 原生PostgreSQL17/PostGIS3.6.2隔离空库恢复通过：18业务表及Alembic表行数与一致快照匹配；171有效国家几何，35原图/科研结果文件SHA256匹配。独立临时验收库验证后移除，没有覆盖当前库。

## Docker待执行步骤

1. 在目标服务器检查Docker Engine和Compose。源码包不包含本机.env、.runtime、用户上传、数据库目录或备份。
2. 复制.env.production.example为.env.production，设置互不相同的强数据库密码和访问令牌；数据库密码使用URL安全字符。不要放入前端构建。
3. 运行`docker compose --env-file .env.production config --quiet`及`docker compose --env-file .env.production build`，随后在临时验收环境运行`docker compose --env-file .env.production up -d`。这些命令尚未实测，本机没有Docker运行时。
4. 后端等待数据库健康，运行Alembic、疾病图像资料种子、随包WHO历史归档及地理/JHU幂等导入，再启动API；独立synchronizer等待后端健康后按远程成功时间周期刷新WHO来源。首次导入耗时需观察健康检查宽限是否适合目标机器。
5. 核验`/api/health/database`、`/api/atlas/source-status`、地图2D/3D/官方事件/省级、人体、真实显微分析/导出/恢复、WHO回测与SEIR。重启容器复查数据及文件；执行卷备份恢复。
6. 前端仅绑定服务器127.0.0.1:8080。正式访问前另行配置TLS、域名和反向代理，保持研究令牌鉴权。当前单用户令牌模型不适合作为多用户上传托管服务；该用途需要账号/权限设计。

## 持久化、备份与恢复

Compose使用postgis/postgis:17-3.6、pathos_data数据库卷、pathos_files文件卷，以及只读/seed数据目录。正式部署应锁定实际镜像digest。不要执行`docker compose down -v`，会删除持久化卷。

原生备份与演练命令：`backend/.venv/Scripts/python.exe scripts/verify_native_restore.py`。工具只接受本项目.env中的本机pathos库，使用pg_export_snapshot与pg_dump创建一致数据库快照，再备份持久化文件（忽略可重建缓存）。在独立新库/新E盘目录恢复，核验行数、空间数据、原图和科研文件哈希；仅移除其自建临时库，保留备份和文件恢复副本。
`.runtime/backups/LATEST.json`的backup_directory和database/files字段指定最近备份；每份另有RESTORE_VERIFICATION.json和工具日志。公共验收摘要在docs/native-restore-validation.json，原始备份不随源码包发送。

服务器恢复必须先停止写入、备份目标、恢复至独立空库和新文件目录，核验数据库/文件关联及哈希后切换。原生演练不替代容器卷、Linux权限或TLS验收。

## 数据与功能限制

WHO DON已使用官方API，不再依赖失效RSS。当前1268篇报告，只保守关联明确的国家/疾病，未知/多国报告保持空位置；有限刷新批次并非所有历史报告。周期进程需保持运行，尚未长期观察。
WHO周统计332280条，JHU省级每日累计37719条，周期与口径分开。JHU是截至2023-03-09的归档；仅中国33省级试点，国家几何171/234覆盖。红色城镇是按真实居民点位置分配的制图估计，不是城市实际病例。
人体完整路径仅COVID-19；五种疾病均有各自核验CDC图片。其他疾病路径、高分辨率显微公开样本、超大瓦片图、科研项目编辑/归档管理、多用户系统、跨浏览器/长期GPU性能仍待完善。TIFF仅第一页；候选分割未接入人工真值评价，不输出准确率。

回测、SEIR与统一档案已实际实现并保存。回测是历史固定起点留出评价；SEIR是假定参数情景，不是实际未来病例预测。详见RESEARCH_METHODS.md。
