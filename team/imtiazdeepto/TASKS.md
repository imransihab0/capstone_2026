# Tasks — Imtiaz Ibna Kamal (`@imtiazdeepto`)

## Done

- [x] Tabular dataset preparation and feature selection for crop suitability
- [x] Four-algorithm comparison: Random Forest, XGBoost, logistic/linear regression, SVM
- [x] FastAPI inference service with typed request/response schemas
- [x] Crop-suitability and price-anomaly endpoints
- [x] Cross-validated benchmark table at `GET /models/compare`
- [x] Latency middleware and a health endpoint the backend polls
- [x] Verified reachable from the agent's SuitabilityNode with live forecast inputs

## Next

- [ ] Persist trained artefacts (`joblib`) so startup does not refit
- [ ] Record the dataset's provenance and row count in the README
- [ ] Add confusion matrices and per-class metrics to the comparison endpoint
- [ ] Calibrate confidence scores — present values are optimistic
- [ ] Expand the feature set with AEZ code, now that the agent supplies it
