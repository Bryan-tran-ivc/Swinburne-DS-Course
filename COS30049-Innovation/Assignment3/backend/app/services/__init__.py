"""Service layer: everything the web routers call to reach data, features and models.

Routers never touch pandas or model files directly; they only use the functions of
`data_pack`, `feature_builder` and `model_registry`.
"""
