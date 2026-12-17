<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.svg">
  <img src="assets/hero-light.svg" width="100%" alt="Hermann Doronin — marine engineer building the AI, and now the silicon, that runs in the engine room. Open to work, Germany.">
</picture>

### Work

<a href="https://github.com/hermandoronin/NautilusQuant"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/nautilusquant-dark.svg"><img src="assets/nautilusquant-light.svg" width="100%" alt="NautilusQuant NQX-S1 — open-source KV-cache compression chip, signed-off IHP SG13G2 130 nm layout, tape-out package ready"></picture></a>

<p>
<a href="https://github.com/hermandoronin/POSEIDON-DIAG"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/poseidon-diag-dark.svg"><img src="assets/poseidon-diag-light.svg" width="49%" alt="POSEIDON-DIAG — marine engine diagnostics in Rust"></picture></a>
<a href="https://github.com/hermandoronin/TRITON-ML"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/triton-ml-dark.svg"><img src="assets/triton-ml-light.svg" width="49%" alt="TRITON-ML — predictive maintenance for ship machinery"></picture></a>
<a href="https://github.com/hermandoronin/AEGIS-MONITOR"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/aegis-monitor-dark.svg"><img src="assets/aegis-monitor-light.svg" width="49%" alt="AEGIS-MONITOR — ship systems dashboard with prioritised alarms"></picture></a>
<a href="https://github.com/hermandoronin/ARGOS"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/argos-dark.svg"><img src="assets/argos-light.svg" width="49%" alt="ARGOS — inspection robot prototype for hulls and tanks"></picture></a>
<a href="https://github.com/hermandoronin/SYNIZ"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/syniz-dark.svg"><img src="assets/syniz-light.svg" width="49%" alt="SYNIZ — TRIZ multi-agent engineering problem solving"></picture></a>
<a href="https://github.com/hermandoronin/arc-computer"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/arc-computer-dark.svg"><img src="assets/arc-computer-light.svg" width="49%" alt="arc-computer — offline engineering knowledge base"></picture></a>
</p>

### How it fits together

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/system-dark.svg">
  <img src="assets/system-light.svg" width="100%" alt="AEGIS-MONITOR feeds ARGOS; ARGOS feeds SYNIZ, TRITON-ML and POSEIDON-DIAG; TRITON-ML feeds NautilusQuant">
</picture>

The robot sees. The ML predicts. TRIZ reasons about the unknown. NautilusQuant fits inference into the satellite pipe, and now into custom silicon. The human makes the final call. **[Engineering vision →](VISION.md)**

### About

3+ years hands-on in commercial marine power plants: medium-speed and high-speed 4-stroke diesel engines, mechanical fuel-injection systems (Bosch P-pump rebuilds), turbocharger overhaul and dynamic balancing, fuel-injector pressure testing, scavenge-space and piston-ring inspection, auxiliary genset servicing, planned-maintenance-system execution. The kind of detail you only learn with grease on your hands.

Hands-on with both legacy mechanically-governed engines (Bosch P-pump with pneumatic and Woodward governors) and modern ECU-controlled repower projects (Caterpillar ADEM, Cummins CM-series, J1939 telemetry).

Every project here came from a problem I saw on board. I solve it at the layer where it actually needs solving: sometimes Python, sometimes a Rust crate over J1939, sometimes RTL taken all the way to a signed-off layout.

| Problem on board | What I built |
|---|---|
| Satellite uplink is 64–512 kbps, cloud AI doesn't fit | **NautilusQuant**: deterministic KV-cache compression, taken to a 130 nm chip |
| Unplanned engine failure stops the ship | **POSEIDON-DIAG**: J1939 / NMEA 2000 diagnostics |
| Time-based maintenance replaces parts that are still healthy | **TRITON-ML**: remaining-useful-life prediction from machinery data |
| Operators ignore alarms past 500+ parameters | **AEGIS-MONITOR**: 3D ship dashboard with prioritised alarms |
| Confined-space inspections are expensive and risk lives | **ARGOS**: inspection robot with edge AI and TRIZ reasoning |
| IMO 2030/2050 demands radical engineering R&D | **SYNIZ**: TRIZ agents debating contradictions to compress R&D cycles |

### Stack

| | |
|---|---|
| **Hardware & silicon** | SystemVerilog · Verilator · Icarus · cocotb · Yosys · SymbiYosys · LibreLane / OpenROAD · KLayout · Magic · Netgen · IHP SG13G2 · GF180MCU · SkyWater 130 |
| **ML / AI** | Python · PyTorch · Triton GPU kernels · ONNX · XGBoost · SHAP |
| **Marine engines** | Medium- and high-speed 4-stroke marine diesel · Bosch P-pump mechanical injection · Woodward UG governors · turbocharger overhaul and balancing · Caterpillar ADEM A4 · Cummins CM-series ECU |
| **Automation & protocols** | J1939-71 · NMEA 2000 · Modbus RTU · OPC UA · IEC 61131-3 PLC · class survey support |
| **Edge & systems** | Rust · Linux · Jetson · Docker · Git |
| **Web & visualisation** | TypeScript · React · Three.js · D3 · FastAPI · Neo4j |

```
Ship power plants     ██████████  marine diesel engines
Propulsion systems    █████████░  overhaul & diagnostics
Auxiliary machinery   █████████░  pumps · compressors · heat exchangers
Engine control        ████████░░  ECU · governor · fuel injection
Dry-dock operations   ████████░░  inspection · repair · reporting
```

### Education

**Operation of Ship Power Plants**: 4-year diploma program, graduated 2022. Thermodynamics, marine diesel engines, steam turbines, auxiliary machinery, ship electrical systems, automation and control.

**STCW**: ISPS · Basic Safety Training (fire prevention, survival, personal safety) · Proficiency in Medical First Aid · Security Awareness Training.

**Languages**: English (working proficiency) · Deutsch (working proficiency) · Русский (native).

### Open to

| Maritime / marine automation | Hardware / ML systems |
|---|---|
| Marine Automation Engineer | Hardware/Software Co-design Engineer |
| Vessel Performance / Condition Monitoring Engineer | FPGA / ASIC Engineer (LLM inference acceleration) |
| Embedded Systems Engineer (Maritime) | ML Inference Optimization Engineer |
| Naval Systems Integration Engineer | Pre-silicon Verification Engineer |

<br>

<p align="center"><sub>
Most software engineers have never touched a marine diesel. Most marine engineers have never written a GPU kernel.<br>
Most GPU engineers have never designed the silicon underneath. Three layers, one engineer.
</sub></p>
