# Indian farm data and model training

Start with one district, one season and a specific question. Household surveys can help you study farm income. District reports can help you compare crop yields. Plot-level soil tests can help you assess crop suitability. These sources describe different populations and do not share a common farmer identifier.

| Need | Source | Practical use |
| --- | --- | --- |
| Farm households | [MoSPI NSS 77th round, Schedule 33.1, 2019](https://microdata.gov.in/NADA/index.php/catalog/157/study-description) | Use the survey documentation and Get Microdata access process for land holdings, production costs and income. Apply survey weights for population estimates. |
| Crop performance | [Ministry of Agriculture district area, production and yield query](https://www.data.desagri.gov.in/website/apy-query-report-web) | Select state, district, crop, season and year. Download reports in a consistent unit. Build district yield baselines. |
| Rainfall | [IMD daily gridded rainfall](https://imdpune.gov.in/cmpg/Griddata/Rainfall_1_NetCDF.html) | Match grid cells to districts and aggregate over the relevant season. Use only weather available at decision time. |
| Nitrogen, phosphorus, potassium and pH | [Soil Health Card scheme](https://soilhealth.dac.gov.in/files/FAQ_Final_English.pdf) | Ask farmers for consent to use their soil test results. Alternatively, request anonymised records from a local laboratory, farmer producer organisation or agricultural extension centre. The linked guide explains the scheme. |
| Sugarcane photos | [Daphal & Koli, Sugarcane Leaf Disease Dataset, 2022, V1](https://data.mendeley.com/datasets/9424skmnrk/1) | 2,569 images collected in Maharashtra. Healthy, mosaic, red rot, rust and yellow disease. CC BY 4.0. Credit the authors, DOI 10.17632/9424skmnrk.1 and describe changes. This set has no insect or animal labels. |

Check each provider's licence before training or sharing. For local collection, explain the purpose and obtain consent. Use random plot IDs. Keep names, phone numbers, Aadhaar, exact home locations and contact lists out of the training CSV. Never treat simulated readings or this app's suggestions as verified outcomes.

## Reproduce the crop baseline

Complete the [local setup](../README.md#run-locally-on-windows), then run these commands in PowerShell from the project root. The first command trains and evaluates both models without changing the saved file. The second repeats training and replaces the file at `ML_MODEL_PATH`. Back up any existing model you want to keep.

```powershell
.\.venv\Scripts\python.exe manage.py train_crops
.\.venv\Scripts\python.exe manage.py train_crops --save
```

The [demonstration dataset](../data/crop_remmendation_dataset.csv) contains 10,000 records across ten crop classes. Its origin and units remain unverified. Both random forests use the same split of 8,000 training rows and 2,000 test rows. The split preserves the proportion of each crop and uses random seed 42.

| Model | Inputs | Accuracy | Balanced accuracy | Macro F1 |
| --- | --- | --- | --- | --- |
| Full | Soil inputs plus temperature, humidity, rainfall, region, season and irrigation method | 80.0% | 43.5% | 0.435 |
| Soil only | Nitrogen, phosphorus, potassium, pH, moisture and soil type | 35.2% | 12.9% | 0.117 |

Balanced accuracy gives each crop equal weight. The full model missed all 31 tomato examples. A classifier that always selected rice would have achieved 37.0% accuracy, higher than the soil-only model. Use the soil-only ranking for demonstration only. The score on an individual suggestion measures the model's confidence in its prediction. It cannot estimate the likelihood of a successful harvest.

## Evaluate your own crop data

Use the [crop training template](../data/crop_training_template.csv) for the expected columns. Keep measurement units consistent and document them separately. Use independently reviewed suitability labels for `Recommended_Crop`. A record of what grew in a district does not establish which crop best suits a specific plot.

Replace the example path below with the path to your labelled CSV.

```powershell
.\.venv\Scripts\python.exe manage.py train_crops --csv "D:\FarmData\my_crops.csv"
```

Add `--save` only after validation and backup. Git ignores the local model files. Regenerate them after a fresh checkout and load only trusted joblib files.

## Build a better local dataset

1. Export the zone CSV from **IoT Monitoring**. Keep only rows where `simulated` is `False`. Probe percentages are relative to the calibrated range. Obtain separate measurements for root-zone water volume, nutrients and pH.
2. Collect the fields in [field_observations_template.csv](../data/field_observations_template.csv). Join soil tests and pre-sowing readings to each plot and season. Keep the original lab units and sampling depth. Estimate irrigation volume from measured flow, not relay time alone.
3. For yield prediction, join district reports and IMD rainfall by district, season and year with matching district boundaries. Keep that dataset aggregated. For local decisions, compare yield and cost outcomes across comparable plots. This requires a separate regression or ranking model.
4. Hold out whole farms and later seasons. Report per-crop recall and failure cases by district. Get agricultural review before acting on a recommendation.

## Optional leaf photo screening

Download the labelled images from the sugarcane dataset listed above. Create one folder for each class directly under the training directory, for example `D:\CaneLeaves\Healthy` and `D:\CaneLeaves\Rust`. Exclude metadata folders. Reserve images from separate farms for independent evaluation and keep those images outside the training directory.

```powershell
.\.venv\Scripts\python.exe manage.py train_leaves "D:\CaneLeaves"
.\.venv\Scripts\python.exe manage.py train_leaves "D:\CaneLeaves" --save
```

The command requires at least two classes with ten or more photos per class. It trains a classifier on colour and edge features and reports scores on a random test split. Run it without `--save` first. Adding `--save` writes the classifier to `ml_models/sugarcane/leaf.pkl`.

After saving, open a [rover stop](FIELD_SETUP.md#scan-four-plants-at-a-time), select a plant and upload a JPEG or PNG. The app retains the predicted label and score and discards the uploaded image. Check the result with a local expert. Camera, lighting and background can affect predictions. Screening for pests requires separate labelled pest photos or an external detector.
