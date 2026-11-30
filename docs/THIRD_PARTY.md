# 资料与依赖来源
- MapLibre GL JS 6.16.0：BSD-3-Clause；Worker 由同版本 npm 包复制，许可见 frontend/public/MAPLIBRE-LICENSE.txt。地图库依赖通过 package-lock.json 锁定。
- 地图影像：Esri / Maxar / Earthstar Geographics，按地图界面显示署名；远程资源，不将影像打入发布包。生产服务应审查影像使用条款和访问额度。
- Natural Earth 国家边界：公共领域。地图边界仅用于地理定位，不构成立场表达。
- WHO COVID-19：周统计原始文件位于 data，来源、许可与SHA256见 data/SOURCE.json。条款：https://data.who.int/dashboards/covid19/data 。
- human_mitosis：David Root，CC0，由 scikit-image 分发；公开例图为该样本无损转为PNG。来源：https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.human_mitosis 。
- 医学资料页采用原创摘要与原文链接，引用 WHO、OpenStax 和原始论文；没有复制论文图片。
- 未使用的早期人体插图候选为LadyofHats/Wikimedia Commons；当前实际交付资产为下列HuBMAP与CDC资料，非早期纯文字阅读方案。

- 预测：scikit-learn StandardScaler/Ridge；SEIR：SciPy solve_ivp；科研PNG：Matplotlib Agg。版本固定在 backend/requirements.txt，方法限制见 docs/RESEARCH_METHODS.md。

- Natural Earth populated places：公共领域；真实城镇点与 POP_MAX 制图人口估计。原始数据及SHA256见 data/SETTLEMENTS-SOURCE.json。说明：https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-populated-places/ 。该选样不是完整人口栅格。
- JHU CSSE COVID-19 历史累计：CC BY 4.0，原始CSV和来源哈希随包保存。来源：https://github.com/CSSEGISandData/COVID-19 。2023-03-09之后未编造新报告。
- 中国省级边界：geoBoundaries gbOpen CHN ADM1（Wikimedia Commons，公共领域），来源与原始/派生边界哈希见 data/JHU-SOURCE.json。仅增加 jhu_name 关联键；未改变边界几何。

- Three.js 0.187.0：MIT，完整许可随 frontend/public/anatomy/THREE-LICENSE.txt。仅人体路由按需加载。
- 人体外形与肺模型：HuBMAP CCF 3D Reference Object Library v1.2，Kristen Browne / NIAID，CC BY 4.0。原始GLB未改变几何或器官相对位置；PATHOS仅在观察器中改变材质、高亮和相机。原始文件与SHA256见 data/HUMAN-ASSETS.json。来源：https://hubmapconsortium.github.io/ccf/pages/ccf-3d-reference-library.html 。
- 肺泡示意：HuBMAP CCF FTU Library，Rachel Bajema，CC BY 4.0。原始SVG保持不变，细胞层仅改变观察视窗，指向原图 Type_II_Pneumocyte_1。该示意不是患者组织切片，也不是病毒感染实拍。来源：https://hubmapconsortium.github.io/ccf/pages/ccf-2d-reference-library.html 。
- 五种病原体电镜：CDC PHIL23354（SARS-CoV-2，Hannah A. Bullock / Azaibi Tamin）、10073（流感，Erskine L. Palmer / M. L. Martin，Frederick Murphy）、12493（登革，Frederick Murphy）、23186（埃博拉，Frederick Murphy）、10707（麻疹，Cynthia S. Goldsmith / William Bellini）。逐记录核验为公共领域，按CDC条款提供署名及免费原始来源。数据文件、下载URL、尺寸与SHA256见 data/PATHOGEN-IMAGES.json。彩色图注明数字着色；图像独立于疫情报告和参考人体。

- GLB无损传输：构建脚本frontend/scripts/prepare-assets.mjs使用Node内置zlib生成gzip副本。解码后与原始文件SHA256一致，不修改解剖几何；模型原始和压缩文件的哈希分别记录在data/HUMAN-ASSETS.json。
- 更高分辨率显微样本尚未打包。本轮核查BBBC008为CC BY-NC-SA3.0，BBBC039为CC0但原图520×696，均未当作已完成的高分辨率样本接入。具体许可依据各数据集官方页面：https://bbbc.broadinstitute.org/BBBC008 、https://bbbc.broadinstitute.org/BBBC039 。
- 人体页「疾病相关器官」缩略图：Human Biology（TRU Pressbooks，开放教育资料）与 Blausen Medical 画廊图像，逐图来源/署名/许可见 `data/ORGAN-IMAGES.json`；仅用于教学性器官关联示意，不用于诊断或商业发行。
