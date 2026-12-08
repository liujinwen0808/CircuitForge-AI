# CircuitForge AI — Constraint-Locked ECO & Automatic Rollback Report

Generated automatically by [`scripts/run_eco_demo.py`](../../scripts/run_eco_demo.py) using `core/eco_engine.py`, `core/rules_engine.py`, and `core/lock_manager.py`.

## Scenario 1: Valid Cost-Down Revision (`r1` → `r2`)
- **Decision**: `COMMITTED`
- **Baseline Cost**: `¥39.01` → **Candidate Cost**: `¥19.67` (**`-19.34` CNY / `-49.6%`**)
- **Deterministic Rules**: baseline=`PASS`, candidate=`PASS`
- **Post-Commit SHA-256**: `39cf3206dc0a9fae91fd4fa91d2394d3184b318bb2625019502a4e8ef7440767`

### BOM Diff Summary
- Added (2): C1-C8 (CAP-0402), R1-R6 (RES-0402)
- Removed (2): C1-C10 (CAP-0402-100nF-10uF), R1-R8 (RES-0402)
- Changed (3): U1: ESP32-S3-WROOM-1-N8R2 -> ESP32-C3-MINI-1-N4, U2: BME280 -> AHT20, U3: SHT40-AD1B -> BMP280

## Scenario 2: Unsafe Cost-Down Revision (`r2` → `r3-unsafe-ldo-0201`)
- **Decision**: `BLOCKED_AND_ROLLED_BACK`
- **Block Reason**: `ECO blocked by deterministic rules gate: ['PWR-001', 'BOM-003']`
- **Pre-Attempt Active Spec SHA-256**: `27a3f50adc1f8962dd1a9b49498b4e9977ef588e79876631489059526c86daa4`
- **Post-Rollback Active Spec SHA-256**: `27a3f50adc1f8962dd1a9b49498b4e9977ef588e79876631489059526c86daa4`
- **Cryptographic Rollback Integrity**: `True` (active revision remains `r2_cost_down`)
