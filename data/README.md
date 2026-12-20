# Farm data files

Choose the file that matches your task. The two templates contain column headers only.

| File | When to use it |
| --- | --- |
| [Demonstration dataset](crop_remmendation_dataset.csv) | Reproduce the crop experiment with 10,000 records. The original source and measurement units are unverified. |
| [Crop training template](crop_training_template.csv) | Prepare the twelve input fields and the `Recommended_Crop` label required by `train_crops`. |
| [Field observation template](field_observations_template.csv) | Record soil tests, weather, irrigation, costs and harvest outcomes by plot and season. Review the observations and assign independent suitability labels before training. |

## From field measurements to training rows

1. In **IoT Monitoring**, select **Download CSV** for a device. Exclude rows where `simulated` is `True`. The export uses UTC timestamps. The dashboard groups runtime by the date in India.
2. Match readings to the correct plot and season using your own plot codes. Keep the measurement method, sampling depth and units with each soil test.
3. Use the training template to prepare a separate CSV. Ask a qualified reviewer to assess which crops suit each plot. The crop a farmer planted and the app's previous predictions are both unsuitable as automatic labels.
4. Store private field records outside the repository. Use the [training guide](../docs/INDIA_DATA.md) to evaluate your CSV before replacing a model.

For device setup and sample uploads, see the [field guide](../docs/FIELD_SETUP.md).
