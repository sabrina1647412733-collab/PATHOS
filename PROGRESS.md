# PATHOS progress — 2026-11-04

## Database checkpoint (partial implementation, not accepted as complete)
- Implemented 18 SQLAlchemy tables, frozen initial Alembic schema, PostGIS extension and geometry GIST indexes.
- Implemented authenticated create/list/read APIs, spatial bbox and time-series queries, upload validation and owner checks.
- Implemented WHO DON RSS sync attempt/retry/raw snapshot/deduplication; not verified successful against live source.
- Docker now uses PostGIS and persistent database/file volumes; startup migrations configured.
- Tests: 8 passed, 1 skipped. PostgreSQL DDL compilation is not a substitute for executing it.
- Environment: docker and psql unavailable; migration execution attempted but no usable local PostgreSQL server. PostGIS not verified. No business rows actually created in a database.
- Pending: actual migration, official source import, spatial/CRUD/upload/experiment integration acceptance, service restart persistence test; COVID CSV ingestion with verified reporting periods and revisions; frontend database integration; artifact API/export, update/delete operations, task worker/resource enforcement, multi-user authentication.
- Earlier Phase 0/1 UI checkpoint: frontend build passed; browser found MapLibre 6 worker-load failure. Globe rendering remains unaccepted and must be fixed; do not claim Phase 1 complete.
- Project, dependencies, virtualenv, caches and storage are E:/AI-Platform/PATHOS or E:/AI-Platform/cache. Existing C-drive Python reused. C-drive incidental tool/app logs not measured; no new C-drive installation authorized or performed for this task.

## Continuation: geography and validation
- Added authenticated WGS84 geometry write API for countries/regions/events, PostGIS validity/bounds checks and source/precision requirements.
- Fixed explicit null bypass on nonnullable defaulted CRUD fields.
- Added API regression tests for null rejection, incorrect country geometry type and upload MIME mismatch. Tests: 11 passed, 1 skipped.
- Rechecked installed services/tools: no reusable Docker/PostgreSQL found. Actual DB and restart acceptance remain pending.


## Verified running checkpoint — supersedes earlier environment blockers
- PATHOS has its own PostgreSQL 17.11 cluster at .runtime/postgres, loopback port 15433. Existing GENESIS installation and data were not modified. Copied existing PostgreSQL binaries into PATHOS runtime, added official PostGIS Windows bundle 3.6.2 there.
- Alembic 0001 executed successfully; 18 application tables created (plus Alembic/PostGIS system tables). postgis_lib_version() = 3.6.2.
- Real DB acceptance suite: 13 passed, zero skipped. Covers disease/country/region writes, event filters, spatial polygon intersection without fictional point geometry, missing observations, image upload/file retrieval, analysis jobs, ML/SEIR record persistence. Test fixtures are explicitly synthetic and cleaned after success.
- WHO official weekly CSV downloaded completely (3,953,945 bytes), parsed and imported: 332,280 observations, 234 countries/areas, one disease. Source release range: 2020-01-05 through 2026-10-18. Source URL and license recorded; no missing values converted to zero. Revisions retain prior values and dataset version.
- PostgreSQL process stopped and restarted; observation count remained 332,280. Actual persistence verified.
- WHO DON RSS returned HTTP 404 after retries; failure saved in data_sync_jobs. No official event rows fabricated. Current DON adapter needs replacement.
- Frontend Worker path fixed with local module assets. Browser verified large satellite globe, China selection with real WHO period/count/source, 2D/3D shared state, country selector and historical play controls. Weekly slider uses database availability; trend gaps preserve missing values. Vite production build passes; large bundle warning remains.
- Public atlas API exposes only public epidemiological projections; private image/research endpoints still require token.
- Start: powershell -File E:/AI-Platform/PATHOS/scripts/Start-PATHOS.ps1. Frontend http://127.0.0.1:5178; backend http://127.0.0.1:8011/docs. Secrets in ignored .env, not in client bundle.
- Outstanding: full COVID download/retry orchestration and revision acceptance test; modern WHO DON adapter; geography import to database; segmentation result/artifact upload/export; update/delete CRUD and job workers; multi-user accounts; disease/human pages, actual segmentation, actual ML and SEIR computation; Docker runtime validation and mobile QA. These are not complete.

## Phase 3 educational catalog checkpoint — 2026-11-04
- Replaced disease and human placeholder routes with database-backed knowledge pages.
- Seeded five disease summaries and five pathogen records using linked WHO fact sheets; one lung organ and one COVID-19 infection mechanism with two primary research references plus OpenStax anatomy reference.
- Seed rerun is idempotent; does not invent observation results or replace epidemiological records. All diagrams are original, explicitly simplified educational schematics, not anatomical scans or experimental images.
- Disease search, selection, shared disease context, source links and human four-scale navigation/zoom/reset implemented. Other diseases show no verified human pathway instead of fabricated anatomy.
- Fixed hidden globe attribution overlay on knowledge pages; history playback suspended while outside atlas.
- Database tests: 15 passed; TypeScript and Vite production build passed (bundle-size warning remains).
- Phase 3 still pending: licensed real scientific imagery, additional organ pathways and full original-spec acceptance. Micro Lab/ML/SEIR computation still pending.

## Phase 4 executable segmentation checkpoint — 2026-11-04
- Micro Lab now supports PNG/JPEG/TIFF upload, provenance/license entry, memory-only access token, CC0 David Root human_mitosis sample, zoom/scroll viewing, rectangular ROI and configurable Gaussian/Otsu/morphology/watershed segmentation.
- Analysis runs in a subprocess with 45-second timeout, one concurrent analysis per API process, 4-million-pixel ROI limit. Database records running/succeeded/failed jobs and parameter/version provenance. Artifact downloads verify owner authentication.
- Saves uint16 label PNG, contour overlay PNG, per-object CSV and result/parameter JSON with SHA256 and file metadata. Areas stay px2, ROI coordinates are ROI-local. No Dice/IoU/accuracy without ground truth; this is candidate foreground/nuclear segmentation, not pathogen detection.
- Real CC0 sample validation: default parameters produced 305 candidates, mean area 101.70491803278688 px2, total area 31020 px2. These are algorithm outputs, not manually confirmed nucleus counts. All four export endpoints verified. Browser upload/sample -> run -> overlay/results verified.
- Automated tests: 19 passed including actual database segmentation, missing-auth artifact access, ROI validation, exported CSV rows and persisted result; frontend production build passes with existing bundle warning.
- Current limitations: TIFF first page only and browser TIFF preview may be unsupported; ROI entered numerically, no drag annotation/OpenSeadragon yet; saved-run reopening UI and archive still pending; single-user token model and process-local concurrency are for initial deployment, not multi-user worker clusters. ML/SEIR actual computation remains next phase.

## UI redesign / predeployment review checkpoint — 2026-11-05
- Rebuilt app shell, uniform native SVG icon navigation, typography, dialogs, memory-only shared research connection; atlas and workspaces are lazy-loaded by route.
- Rebuilt large globe composition, collapsed default panels, compact weekly timeline, Chinese region search, ordered statistics, labelled trend axes/hover, loading/empty/error distinctions and consolidated map controls. Fixed MapLibre container size after lazy CSS loads with explicit dimensions and ResizeObserver.
- Disease catalog compacted into reading layout. Removed low-quality hand-drawn anatomy. External public-domain image downloads failed; intentionally uses source-reading layout and external references instead of broken or invented images.
- Micro Lab now has image-first toolbar/200px settings/240px results/statusbar, one export menu, drag ROI synchronized with numeric coordinates, result scope and dirty-parameter warning. Browser verified full sample count305 and ROI 71,63,168,139 count21 as algorithm outputs only.
- Desktop1440x900 and390px viewport reviewed. No document horizontal overflow in narrow Micro Lab. Public statistics and protected research records remain separate.
- Production build passes. Native database suite plus production MIME/SPA regression:20 passed,0 skipped; one existing Starlette deprecation warning. MapLibre chunk remains >500kB; initial shell is separately loaded.
- Production preview served on loopback5180. Discovered and fixed .mjs strict MIME issue; JavaScript content type configured in preview and Nginx, Worker uses versioned absolute URL to avoid cached wrong MIME. Subsequent production projection checks passed.
- Compose updated to PostgreSQL17/PostGIS3.6, migration/seed startup, database-aware healthcheck, persistent DB/files, read-only WHO seed mount, loopback binding and restart policy. Docker build/run NOT tested because runtime unavailable.
- Native database+files backup created; dump listing verified. Full restore drill remains pending. Source/data bundle excludes credentials, user uploads, runtime, dependencies and backups. Deployment docs explicitly distinguish UI review from full product readiness.
- Not performed: server upload, image publishing, production migration, domain/TLS binding or public release. ML/SEIR computation and unified archive still incomplete. Formal deployment requires Docker startup and recovery/TLS acceptance.

## Phase 5 / archive executable checkpoint — 2026-11-05
- Added actual StandardScaler+Ridge fixed-origin recursive holdout evaluation on real WHO weekly new-case observations; constant last-training-value baseline, actual MAE/RMSE. Four lags, alpha explicit, no tuning on test set. Training >=30 weeks, test4..26, <=400 total. Missing/negative/nonfinite/discontinuous values rejected, no imputation.
- Saved frozen input snapshot (observation ID/date/value/revision/version), SHA256, dependency versions, train/test periods and per-week baseline/model/actual output to forecast_experiments. Database schema unchanged.
- Added actual closed-population SEIR solve_ivp integration, parameter validation, base/comparison scenarios, explicit simulation labels, peak and assumed R0. Initial compartment total checked; numerical nonnegativity and mass conservation tested.
- Added authenticated unified archive of forecasts/simulations/microscopy jobs, record reopen, full JSON/curve CSV/Matplotlib PNG exports. Simulation CSV includes comparison compartment columns. PNG excludes unsupported Chinese font requirements.
- UI /studio and /archive replace placeholders, share in-memory research connection, distinguish historical holdout from simulation. Saved outputs remain labelled with original periods/parameters.
- Automated suite24 passed,0 skipped (one existing Starlette warning). Tests perturb heldout labels to verify unchanged predictions, verify missing/revised rejection and SEIR conservation, run actual WHO DE holdout, persist/read/export both experiments, verify PNG dimensions.
- Browser verified actual DE2021-01-03..2023-01-01 evaluation split2022-10-02; Ridge performed worse than persistence baseline and is displayed honestly. Browser also ran SEIR100000 population scenario and reopened saved simulation in archive.
- Production frontend build passed; native servers refreshed. Formal deployment remains unperformed, Docker/TLS/restore gates pending. This is a baseline research implementation; rolling validation, predictive intervals, model selection, calibration to outbreaks and advanced archive/project management remain future work.

- Final check: API processes restarted; saved WHO forecast reopened successfully. JSON/CSV/PNG exports from both real saved experiments verified and saved locally under docs/experiments (not included in source package). 390px archive document width equals viewport width.

## Real weekly country case red points — 2026-11-05
- Implemented public /api/atlas/case-points GeoJSON from actual WHO weekly country observations, using a single global report week <= selected date. Positive reported values only; missing, zero/negative revisions and countries without a Natural Earth cartographic anchor are not fabricated into points.
- Point properties retain observation/source/period/unit and explicit country-level precision. Coordinates are Natural Earth country label anchors, NOT event coordinates, city locations or individual cases. data/country-labels.json is mounted read-only for Docker.
- Map renders red core + ring + soft halo, size by actual report count, same source in globe/2D. Default visible, optional toggle, date/disease/metric changes update the dataset. Clicking a red core opens country statistics. Legend names the report week and geographic limitations.
- 2023-01-01 snapshot contains140 mapped positive country/area reports; this is not a worldwide case total or event count.
- Native tests26 passed,0 skipped; frontend production build passed. Browser verified actual China red-point click, country report values, layer toggle and projection switch. Date-changing state showed matching weekly metadata; no random marker positions or fake events added.

## Settlement-weighted red map revision — 2026-11-05
- Supersedes the country-sized bubbles and intermediate uniform dot texture. Removed all generated dot grids/fill patterns. Red positions now remain identical to real Natural Earth settlement coordinates; 7,320 valid population-weighted settlement samples bundled with source hashes.
- National report totals still come from PostgreSQL WHO observations. A separate visual proxy distributes each positive regional total across its recorded settlement population weights; logarithmic brightness is cartographic only. No estimated city counts are persisted as observations or presented as reported cases. Missing/zero/negative/invalid reports do not generate points. Sample selection/mixed-year metro estimates are documented; blank areas do not imply no infection.
- Added China provincial pilot using JHU CSSE archived daily cumulative reports (33 province-level records, 2020-01-22..2023-03-09) and geoBoundaries polygons. Verified values against the archived original CSV. This is a read-only, hashed file source; database import/automated refresh and global province coverage remain incomplete. WHO weekly new reports and JHU daily cumulative counts remain distinct.
- Settlement-to-province associations use point-in-polygon and omit unmatched/ambiguous locations. Tibetan towns remain eligible; no blanket masking of Tibet. Current 2023-01-01 snapshot: national mode 140 positive mapped regions / 6,690 settlement symbols; provincial mode 33 regions / 395 eligible settlement symbols. Symbols are not individual patients.
- Shared globe/2D, optional estimated layer, province click details (Chinese labels), report metric/period labels, and missing-date empty state implemented. Global legend moved away from the explore button; mobile legend compacted. 390px document width equals viewport width and button/legend bounds do not overlap.
- Backend29 tests passed,0 skipped (one existing Starlette deprecation warning); frontend3 meaningful proxy tests passed (original coordinates, group weight totals, no input mutation, invalid/missing suppression, provincial isolation); TypeScript and production build passed, existing MapLibre bundle size warning remains.
- Browser verified actual 33-region JHU response, province click (Anhui1,745 cumulative on2023-01-01), estimated layer off/on, 2D/3D and final desktop/mobile layout. Saved screenshots10/11/12 under docs/ui-review. README and provenance/license docs updated. Preview refreshed at http://127.0.0.1:5180/.
- No public deployment performed. Existing Docker/TLS/full restore validation gates remain open.

## Unified M1/M2 data and UI checkpoint — 2026-11-05
- User requested one synchronized plan. docs/MASTER_EXECUTION_PLAN.md is the execution entry; UX_REWORK_PLAN.md supplies page design within the same milestones. M3 human/disease visuals, M4 microscopy display/history and M5 full UI/acceptance remain pending.
- Replaced failed RSS with actual official WHO /api/news/diseaseoutbreaknews OData. Raw selected-field snapshots, stable IDs, source modifications, deduplication, revision history, timezone validation, future-publication exclusion and safely encoded canonical source links implemented. Actual database now1268 reports/1268 distinct source URLs;529 conservative country matches;0 invented event points. Unresolved/multi-country reports remain unlocated. No clinical/case-count observations extracted from prose.
- Actual WHO COVID download succeeded; unchanged file wrote0 new observations. Real repeat DON refresh wrote0 changes. Bounded snapshots do not imply complete coverage. Periodic refresh orders by LastModified; original report dates use PublicationDateAndTime when present, independent of content migration/publication fields.
- Source runner persists attempts, failures and last successful data;3 attempts with backoff, PostgreSQL advisory source locks, interrupted-running-job recovery. Separate periodic process default6h; failed sources retry after5min; one source failure does not stop others. Remote success timestamp is distinct from local seed import so startup seed cannot falsely suppress overdue network refresh.
- Native periodic worker is running and logged successful DON/COVID refreshes, both0 new rows. Start script starts it hidden using E-disk PID/log paths; no OS scheduler installed. Compose adds separate worker but container execution remains untested. Long-duration scheduling/operational soak not yet verified.
- Applied Alembic0002 to actual PostGIS: geography provenance columns on countries/regions and report provenance on events. Imported171 Natural Earth country polygons,33 geoBoundaries provincial polygons,37719 JHU cumulative daily observations. Total statistical observations369999 (WHO332280 + JHU37719). Repairs via ST_MakeValid documented in provenance; missing boundaries not fabricated. Repeat import adds0 observations.
- Public country/province GeoJSON, provincial counts, source status and WHO official report read APIs now use database. Fixed national atlas query to exclude regional observations; JHU cumulative daily data never merges with WHO weekly series. Archived JHU source hash pinned; later data require separate reviewed import.
- Actual PostGIS/bbox tests against real official country-level reports, revision/missing/dedup tests with isolated synthetic test sources cleaned afterward, failure retention and retry tests, original JHU CSV comparison passed. Backend34 passed; frontend3 passed; production build passed with existing bundle warning. A historical-empty assumption in a test was corrected: WHO legitimately returned pre2020 historical reports; date filtering is verified against report time instead.
- Browser verified real WHO Dengue/Bangladesh report2022-11-29, canonical original link, country-boundary focus, separate report/statistics tabs and suppressing unrelated case symbols during event reading. Province DB layer33 regions, 2D/3D and source status verified. Screenshot docs/ui-review/13-official-events-database.png. API processes restarted and data remained readable.
- Remaining limits: country boundaries171/234, province coverage China33 only, DON mapping529/1268 and bounded source pages, long-run daemon soak and Docker not accepted. Complete body visualization, licensed disease images, microscopy history restore/display fix and full UI rework are next on the unified plan, not completed by this checkpoint.

## Unified M3 human and disease visual checkpoint — 2026-11-05
- Acquired original HuBMAP CCF v1.2 male body skin and lung GLBs (5,931,700 +6,355,840 bytes), verified primary library CC BY4.0 terms and credited Kristen Browne/NIAID. Preserved source anatomy/coordinate system; original SHA256 and source URLs recorded. Three.js0.187.0 renderer uses actual geometry, OrbitControls, ray-picked lungs, smooth focus/reset and reduced-motion support; GPU resources disposed on route exit. Raw model12.3MB and >500kB viewer bundle remain optimization work, not claimed within10MB budget.
- Added full COVID-19 path: whole body → red research-associated lung → focused 3D organ → expert-curated HuBMAP pulmonary-alveolus SVG → original annotated type-II-pneumocyte viewport → independent CDC SARS-CoV-2 TEM. No generated anatomy or inferred infection imagery. Original SVG remains unchanged; cell source ID/crop viewbox stored in database image_sources. Breadcrumb reflects visited levels; both progressive actions and keyboard buttons work.
- Neutral body plus explicitly unavailable path for other diseases; no reuse of COVID pathway under different disease names. Source credit retained in neutral view. Original primary literature remains available.
- Five distinct CDC PHIL records and local700px images, captions, image types, credits, source URLs, hashes and dimensions added to pathogen structure JSON. Rebuilt disease page around a specimen image and reading flow, native-image dialog; new human page uses continuous canvas rather than repeated cards.
- Reference image viewer separates fit from native100%; does not enlarge by default. Fixed ResizeObserver auto-fit overriding manually selected100%. Actual browser narrow viewport measured700 source pixels as700 CSSpx at100%, with document width390 (local image scrolling). Shared image-coordinate/ROI math tests added for microscopy reuse.
- Actual browser verified full-body rendering, drag to side view, ray-click lung and focus, tissue hotspot, cell viewport, pathogen image, back navigation, disease/Measles image dialog and neutral Measles pathway.1440x900 desktop and390px human viewport reviewed; no horizontal document overflow in390px path.
- Backend36 passed (including original asset/hash/license references); frontend6 passed; build passed with existing bundle-size warnings. Screenshots14 lung focus and15 full body saved in docs/ui-review. Full cross-browser/1920px acceptance and asset compression remain M5.
- M4 microscopy history restore and native pixel/ROI display is now in progress, not yet accepted. M1/M2 data and daemon remain active.

## Unified M4 microscopy and M5 local acceptance checkpoint — 2026-11-05
- Replaced stretched microscopy display with native-pixel source viewing, fit (never auto-upscale),100%, wheel zoom, pan and a separate ROI tool. Saved ROI overlays/masks retain full-image context and their saved origin independently of subsequently edited parameters. Fixed right/bottom selection boundary exclusion; candidate list/search locates source centroids. Analysis purpose and manual review are explained before/after actual computation.
- Added protected history/reopen/first-page preview/binary-mask-view APIs. Reopen verifies original and result hashes and stored parameter consistency; owner checks cover both image and job. Original uint16 TIFF remains byte-identical; only preview intensity is normalized. Derived PNG cache writes are atomic. Missing/modified files produce explicit errors, no fabricated replacement result.
- Real browser sample analysis ROI71,63,168,139 produced21 candidates,103.71px2 mean and2178px2 total. Native100% measured512 source pixels as512CSSpx, overlay71/63/168/139. Restored prior full-image305-candidate experiment and located candidate305. Reload/reconnect restored21-candidate original/ROI/parameters/results; modifiedROI72 kept saved overlay at71 with dirty warning. Archive link restores the same analysis. This remains algorithm output, not validated nuclei counts.
- Archive now supports SQL UNION-backed owner-isolated kind/title/ISO/algorithm-version/UTC-date filtering, stable sorting, total count and20-item UI pagination. API tests cover pagination, literal-percent search, invalid/date windows, other-owner exclusion and record rejection. New UI uses continuous rows, curve-first reading, compact metric tables and collapsible parameters; graphs support arrow/Home/End keyboard readings and locally scrolling narrow charts.
- Fixed circular imports exposed by independent research-test execution: common auth/storage/DB dependencies now live outside app.main. Workers can import storage helpers without initializing the web app. Added workspace error fallback for obsolete lazy resources after a build, with a visible refresh action.
- Build generates gzip copies of unchanged HuBMAP GLBs:12287540 original bytes →7601435 transport bytes. Production preview negotiates Content-Encoding/Vary correctly, including gzip;q=0; decoded hashes match originals. Nginx gzip_static configured but Docker remains untested. Three/MapLibre chunks still exceed500kB; no warning suppression.
- Full backend38 passed, frontend6 passed, zero skipped; production build passed with existing volume warnings and one backend dependency deprecation warning. Live HTTP smoke28 positive/5 negative passed, including private401 and absent assets/.env404. Browser reviewed1440x900,1920x1080 and390px; screenshot16 microscopy restored ROI,17 filtered1920 archive,18 compressed-model1920 human. Chart End key exposed actual saved final point. Single browser family only.
- Actual native recovery drill created an exported consistent database snapshot and file archive, restored into a separate new database/directory, matched18 business tables plusAlembic counts, verifiedPostGIS3.6.2/171 valid country geometries and35 image/artifact hashes. Temporary self-created DB removed after checks; active DB unchanged. Evidence docs/native-restore-validation.json; new backup location .runtime/backups/LATEST.json. Native API services restarted successfully and existing experiments remained readable.
- Start-PATHOS now includes idempotent catalog seed and optional-ProductionPreview build/start. Runtime/data/caches/backups remainE. No public deployment or newC toolchain installation.
- M1—M4 first checkpoints and M5 first local UI/acceptance pass are delivered, not the entire future product. Remaining: higher-resolution public microscopy sample/very-large-image tiling; additional disease-organ pathways; global provincial/boundary coverage; research project edit/archive management; multi-user accounts; long-run sync/GPU/cross-browser checks. Deployment gates: Docker build/start/volume restore andTLS. Reviewed BBBC candidates were not falsely presented as an integrated high-resolution sample.

- Final launcher check: legacy Windows powershell rejected the local script due its execution policy. Reused existing PowerShell7 (pwsh) successfully, without changing execution policy: migration/catalog/WHO/geography idempotent,171 country/33 province boundaries and0 additional observations. README/deployment commands now explicitly use pwsh.
- PowerShell7 production-preview startup flag also executed successfully end to end: migrations/seeds/imports, unchanged0 provincial observations, frontend build and active5180 preview. Source/data/UI review package refreshed at releases/PATHOS-LOCAL-REVIEW-20261105.zip; credentials/runtime/uploads/backups excluded andZIP/manifest checks passed.


## 连续红点回放优化 — 2026-11-06
- 去除按日期清空病例图层再重绘的逻辑。国家/省级几何和真实居民点坐标在同一尺度内只装载一次；promoteId保留稳定字符串ID，按feature-state更新显示参数，用单调global-state时钟连续改变红点强度、光晕、透明度和区域底色。新增点淡入、退出点淡出；切换日期从当前可见值继续，不改变实际坐标。
- 真实统计与视觉插值分开：病例数、统计周期、来源不插值；图例保留实际报告日期，缓冲时注明暂留上一期，过渡时注明仅视觉动画。缺失/负修订不变成零病例，不插入虚构日报。统计面板继续读取原始接口。
- 预取后两期报告，合并前台/预取重复请求；报告LRU缓存最多12项，静态资产最多3项。只有数据和过渡就绪后才推进下一期。拖动80ms合并请求，过期响应不覆盖最新选择。网络错误保留旧画面并停止回放，失败缓存可重试。
- 暂停取消动画帧并冻结时间，继续从相同位置恢复；1x/2x/4x同时作用于过渡和停留，减弱动态效果偏好跳过平滑动画。实际帧率/网络仍影响墙钟速度，未宣称跨设备恒定FPS。
- WHO按真实周报推进，中国JHU归档改成逐日时间轴并限制2020-01-22..2023-03-09，切入省级时将超范围日期限制到归档边界。变更报告日期时关闭旧省级读数，点击仍返回对应原始报告。
- 自动化：前端10项通过（新增固定坐标与真实统计不插值、出现/消退、中断续接、预取合并/LRU/失败重试）；后端38项通过，零跳过，一项已有Starlette弃用提示。TypeScript/Vite构建通过，原有包体积警告保留；运行中生产预览HTTP28正向/5拒绝检查通过。
- 实际浏览器5178与5180验证：全球周回放、1x/2x/4x、暂停/继续、真实鼠标拖动及键盘定位、2D/3D、中国省级逐日回放。生产暂停前后DOM动画时钟11262.0与日期2023-02-26保持不变；省级暂停时钟21251.6与日期2023-01-15保持不变。甘肃点击显示2023-01-23累计1742人，来源和周期明确。控制台无地图错误。
- 生产截图docs/ui-review/19-continuous-playback-paused.png。用户原有5178首页恢复到默认全球视图，临时生产检查标签已关闭。仅修改本项目与E盘文件，无新依赖或部署。

- 同日边界补查：末期暂停不再触发从起点重播；从任意研究日期开始，下一期对齐来源真实报告日，避免最后一个报告期被跳过。新增报告周期/末期单元测试，前端11项通过。浏览器从2026-10-11播放到2026-10-18后自动停止，未越界、未跳回，控制台无错误。
- 本机服务停止后已用既有pwsh启动脚本重新启动数据库/API/同步/两种预览，种子新增观测0。修正本地HTTP验收脚本受环境代理影响的问题，只对回环验收请求关闭环境代理继承，没有修改系统代理或远程同步设置；28正向/5拒绝检查通过。

## 源码交付文件 — 2026-11-06
新增压缩包入口交付说明.md，明确当前电脑启动、新环境准备、交付范围、已验证结果及未完成项。交付文件releases/PATHOS-交付包-20261106.zip包含最新源码、公开数据、前端构建与验收证据；排除凭证、运行时、依赖、备份和私有文件。压缩包CRC、逐文件SHA256与来源文件一致性均核验。

## 红点图层离线加载修复 — 2026-11-07
- 定位交付文档遗留问题：服务器无外网时 Esri 瓦片请求挂起，MapLibre `load` 事件永不触发，旧版 Atlas 把红点图层挂载与 `ready` 绑定在 `load` 上，导致国界正常但红点不出现、图例一直「加载中」。API `/api/atlas/case-points` 与 `/settlements.geojson` 均正常返回 200。
- 修复：`frontend/src/Atlas.tsx` 改为 `style.load` 优先、`load` 兜底挂载 `case-points`/`settlement-proxy` 及图层并设置 `ready`，红点初始化与卫星底图解耦；`backend/app/preview.py` 为 `.geojson` 返回 `application/geo+json`；新增 `scripts/verify_atlas_offline.js` 用无头 Edge+CDP 挂起 Esri 请求做回归。
- 验证：修复前复现「加载中…/正在加载地理影像…」；修复后 16 个挂起瓦片请求下仍显示 `2023-01-01 · 140 个国家/地区`、`真实城镇坐标 · 6690 处`，国界与红点均正常。前后截图 `docs/ui-review/20-red-dot-offline-before.png`、`20-red-dot-offline-fixed.png`，机器可读结果 `docs/red-dot-offline-verification.json`。
- 回归：后端 38 passed / 0 skipped；前端 11/11 passed；生产构建通过（保留既有 >500kB 警告）；HTTP 28 正向 + 5 拒绝检查通过。数据库业务数据与 API 无变更；顺带清理了历史失败测试遗留的 `TEST ONLY` 记录，并把 `tests/test_acceptance.py` 清理逻辑改为 `finally` 必执行、ISO2 改为选未占用编码，避免再次污染。
- 交付记录：`docs/FIX-RED-DOT-OFFLINE-20261107.md`；服务器更新只需替换整个 `frontend/dist` 与 `backend/app/preview.py` 后重启 5180。

## 全屏地图与无框界面重做 — 2026-11-07
- 首页改为默认全屏地图：地图铺满视口，顶栏改为悬浮玻璃条；左侧导航全站统一为默认收起的抽屉（桌面/移动一致），点击左上菜单按钮打开。
- 时间轴修复：不再按五个等分点取年份（旧显示 2020/2021/2023/2025/2026，缺 2022/2024），改为按真实年份边界计算刻度；新增报告期标签、报告日期和地区数，速度改为 1×/2×/4× 分段按钮。
- 「研究连接」改为「登录系统」（方案 B）：新增独立 `/login` 页面与后端 `user_accounts` / `user_sessions` 表；首次创建管理员账号，之后用户名/密码登录，PBKDF2-SHA256 密码哈希与 12 小时服务端会话；保留 `PATHOS_API_TOKEN` 作为脚本通道。
- 全站去框线：新增 `frontend/src/theme.css`，用三层背景色、间距和字号建立层级，仅保留必要输入/选中/弹窗边界；疾病、人体、显微、科研、档案页面同步重排。
- 科研工作台新增默认「全球情景」：本地世界地图 + 红点扩散 + 每日新增曲线，可调起点国家、R₀、感染期、初始病例、流动强度；明确标注示意、非真实预测，不写入数据库。
- 人体探索加强视觉：半透明蓝灰人体材质、轮廓光、肺部暖红自发光、地面扫描环与网格背景；新增「疾病相关器官」图，覆盖肺、心、脑、肝、脾、肾、肠道、皮肤、淋巴结，五种疾病可切换高亮与说明。
- 显微实验室新增可选真值掩膜评估：上传同尺寸二值掩膜后计算 Dice、IoU、精确率、召回率、像素准确率；无真值时不报告准确率。
- 新增生成式装饰图 `frontend/public/textures/world-map-dark.png`（`scripts/build_world_texture.py` 从本地 Natural Earth 国界生成），用于登录弹窗视觉背景；无外部图片/许可风险。
- 验收：前端 11/11 passed，生产构建通过（保留 >500kB 警告）；1440/390 全页面无横向溢出；截图与细节见 `docs/UI-REVAMP-20261107.md`。真实多用户账号体系（方案 B）不在本次范围。
