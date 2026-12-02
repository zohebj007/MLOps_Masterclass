# train_uc.py
import mlflow
import pandas as pd
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler

# ---------- Set UC tracking ----------
mlflow.set_registry_uri("databricks-uc")

# ---------- Load & preprocess ----------
data = pd.read_csv("diabetes_cleaned.csv")
X = pd.DataFrame(data.data, columns=data.feature_names)
y = pd.Series(data.target, name="target")

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

X_train, X_test, y_train, y_test = train_test_split(
    X_scaled, y, test_size=0.2, random_state=42
)

# ---------- Train ----------
model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X_train, y_train)

# ---------- Log to UC ----------
with mlflow.start_run() as run:
    mlflow.log_param("n_estimators", 100)
    mlflow.log_metric("accuracy", model.score(X_test, y_test))

    mlflow.sklearn.log_model(
        sk_model=model,
        artifact_path="model",
        registered_model_name="mlops_catalog.mlops_schema.iris_model"
    )
    print(f"Model logged to UC. Run ID: {run.info.run_id}")