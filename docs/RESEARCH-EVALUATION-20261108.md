# PATHOS 科研评估能力说明 — 2026-11-08

## 目标

显微实验室原来的输出是“候选细胞核/前景区域数量与面积”，没有真值时不报告准确率。现在增加**可选的真值掩膜评估**，让同一套分割流程可以用于论文中的方法对比。

## 使用方式

1. 在显微实验室打开图像（或公开示例）。
2. 完成一次候选区域分割。
3. 在右侧「真值评估（可选）」点击「选择真值掩膜」。
4. 上传与图像**同尺寸**的二值真值掩膜（前景为白色；PNG/JPEG/TIFF 均可）。
5. 点击「计算指标」。

系统会保存评估结果，重新打开历史实验时仍能恢复指标。

## 指标

- **Dice**：`2TP / (2TP + FP + FN)`
- **IoU**：`TP / (TP + FP + FN)`
- **Precision（精确率）**：`TP / (TP + FP)`
- **Recall（召回率）**：`TP / (TP + FN)`
- **Pixel Accuracy（像素准确率）**：`(TP + TN) / 全部像素`

其中 TP/FP/FN/TN 均按二值前景像素计算。

## API

`POST /api/micro/jobs/{job_id}/evaluate`

- Content-Type：`multipart/form-data`
- 字段：`ground_truth` 文件
- 返回：`evaluation.metrics`、真值哈希、评估版本、坐标范围
- 保存：`segmentation_results.evaluation`、`ground_truth_artifact_id`

支持 ROI：真值先按整图尺寸校验，再裁剪到该次分析使用的 ROI。

## 研究证据包

完成一次分析后，可点击「导出研究证据包（ZIP）」获取：

- `original/`：原始图像
- `artifacts/labels.png`、`overlay.png`、`objects.csv`、`result.json`
- `evidence.json`：任务参数、算法版本、图像 SHA256、文件清单、统计和真值评估
- `README.txt`：用途与非临床声明

接口：`GET /api/micro/jobs/{job_id}/evidence`

## 适合支撑的论文实验

- 方法对比：同一批图像分别用 Otsu/morphology/watershed 参数运行，比较 Dice / IoU / Recall
- 参数敏感性：改变 `min_area`、`sigma`、`min_distance`，观察指标变化
- 误检/漏检分析：用 FP/FN 像素数量解释错误来源
- 可复现记录：每次运行保存参数、图像 SHA256、评估版本和真值哈希

## 附：预测回测的不确定性

科研工作台的 Ridge/持平基线回测现在同时返回 **95% bootstrap 置信区间**：

- 非参数 bootstrap，对测试期残差重采样 2000 次
- 固定随机种子 `20261108`，结果可复现
- 页面显示 MAE/RMSE 及 `[下限, 上限]`
- 同时报告 **Ridge − 持平基线 MAE 差值** 及其 95% CI；负值表示 Ridge 更好
- 仅作为测试集指标不确定性的近似，不替代外部验证

## 边界

- 指标只反映“上传真值 vs 本次预测”，**不等于临床诊断准确率**
- 需要用户提供可信的标注掩膜；没有真值时不报告准确率
- 真值必须与图像同尺寸；ROI 分析会先裁剪真值
- 当前未内置公开基准数据集，论文实验应使用有明确许可、有标注方案的数据集
