## 1. OpenSpec Foundation

- [x] 1.1 Define and write the proposal, design, and task artifacts for the v1 simulator
- [x] 1.2 Lock the narrow v1 scope: bounded world, multiple nodes, one moving source, exported files

## 2. Project Scaffold

- [x] 2.1 Create the Python package structure and `pyproject.toml`
- [x] 2.2 Add a README with quick-start instructions
- [x] 2.3 Add an example scenario config

## 3. Scenario Runtime

- [x] 3.1 Implement scenario parsing and validation
- [x] 3.2 Implement trajectory sampling from timed waypoints
- [x] 3.3 Implement node-local microphone geometry resolution

## 4. Sensor Simulation

- [x] 4.1 Implement first-pass propagation delay and attenuation
- [x] 4.2 Generate per-node multichannel audio for one moving source
- [x] 4.3 Export node metadata and run metadata

## 5. Run Export And Smoke Test

- [x] 5.1 Write copied scenario config and ground truth CSV to output folders
- [x] 5.2 Add a CLI entrypoint to run scenarios from disk
- [x] 5.3 Run a smoke test with multiple nodes and verify outputs are written
