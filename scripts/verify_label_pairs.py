import pandas as pd

df = pd.read_csv("prepared_data/splits/model_manifest.csv")

pairs = [
    ("pepper_,_bell_bacterial_spot", "pepper_bell_bacterial_spot"),
    ("pepper_,_bell_healthy", "pepper_bell_healthy"),
    ("pepper_,_bell_bacterial_spot", "pepper_bell_bell_bacterial_spot"),
    ("pepper_bell_bacterial_spot", "pepper_bell_bell_bacterial_spot"),
    ("tomato_spider_mites_two-spotted_spider_mite",
     "tomato_spider_mites_two_spotted_spider_mite"),
    ("plum_plum_pocket_disease", "plum_pocket_disease"),
    ("celery_early_blight", "celery_celery_early_blight"),
    ("celery_anthracnose", "celery_celery_anthracnose"),
    ("eggplant_cercospora_spot",
     "eggplant_eggplant_cercospora_spot"),
    ("wheat_wheat_bacterial_streak_(black_chaff)_black_chaff_()",
     "wheat_wheat_bacterial_streak_(black_chaff)black_chaff_()"),
]

for a, b in pairs:
    print("\n" + "=" * 80)
    print(f"PAIR: {a}  <-->  {b}")

    for label in (a, b):
        subset = df[df["label"] == label]

        if subset.empty:
            print(f"\nLABEL NOT FOUND: {label}")
            continue

        print(f"\nLABEL: {label}")
        print(f"TOTAL: {len(subset)}")

        print("\nSplit distribution:")
        print(subset["split"].value_counts().to_string())

        print("\nSample records:")
        columns = [
            "label", "crop", "disease", "source",
            "split", "model_image_path"
        ]
        print(subset[columns].head(3).to_string(index=False))
