# Nomoyra Grid Shield — Product & Embedded System Charter

**Status:** PRODUCT DIRECTION APPROVED FOR ENGINEERING DEVELOPMENT  
**Repository branch:** `refactor/software-multitechnology`  
**Decision date:** 2026-12-14  
**Scope:** Product definition, embedded-controller requirements, research and validation plan.

## 1. Product decision

Nomoyra Grid Shield is the selected product direction for Nomoyra Grid. It is a predictive supervisory controller for energy autonomy and continuity of prioritized loads in existing PV+BESS installations, especially isolated systems or sites with unreliable grid supply and/or diesel backup.

The product does not replace the inverter, MPPT, BMS, protection relays, generator controller or plant SCADA. It supervises the energy subsystem using read-only telemetry wherever possible and actuates only explicitly designated secondary-load feeders through suitably rated, electrically isolated relays/contactors or remote I/O.

The product objective is to anticipate energy deficits and preserve the supply of critical loads by estimating a dynamic battery reserve and, when justified, shedding/reconnecting secondary loads according to a configured priority policy. It must not claim guaranteed zero outages or savings before measured validation.

This is the committed product direction for the next engineering phase. It is not yet a commercially validated business or field-proven controller.

## 2. Existing assets and evidence boundary

The project has an existing electrical subsystem: PV generation, MPPT, battery/BMS, inverter, distribution, loads and instrumentation. The exact OEM models, electrical ratings, register maps, exposed protocols and actuator wiring must be inventoried before physical integration.

The existing differentiated software asset is a multivariable probabilistic solar-generation forecast. Its inputs, output schema, forecast horizon, quantile calibration, runtime, operational weather-input limitations and deployment interface must be inspected and frozen as an explicit software contract before integration.

Do not represent the existing forecasting work as an already deployed EMS, optimizer, demand forecast, battery controller or field-validated autonomous control system. Any demand estimator, battery state estimator, dispatch logic, supervisory controller, firmware and HIL integration described below are development work until implemented and tested.

## 3. Target problem and operating scenario

PV+BESS systems may experience multi-hour or multi-day energy deficits due to low solar generation, forecast uncertainty and sustained demand. A purely reactive low-SoC/low-voltage cut-off may protect equipment but can disconnect all downstream loads without preserving service priorities.

Grid Shield adds a supervisory layer that:
1. Reads available PV, battery, inverter, feeder and load telemetry.
2. Estimates the energy state and near-term demand.
3. Uses lower-tail probabilistic PV forecasts to quantify plausible energy shortfall over a configurable critical horizon.
4. Calculates a dynamic reserve target subject to BMS/inverter limits.
5. Predicts whether the reserve is at risk.
6. Issues warnings and, when enabled, staged load-shedding/reconnection commands only to approved secondary feeders.
7. Logs inputs, decisions, command acknowledgements, overrides and faults for audit.

Load classes and feeder powers are configurable experiment parameters. Their existence and composition are not a precondition for developing the controller: synthetic, replayed and measured profiles must be supported in simulation and HIL. Field deployment requires a real approved load hierarchy and electrical review.

## 4. System boundary and safety principles

### Inside Grid Shield
- Telemetry acquisition and normalization.
- Data-quality, timestamp and communication-health checks.
- State estimation using available measured signals.
- Probabilistic PV forecast ingestion and validation.
- Short-horizon demand estimation (initially transparent baseline methods).
- Dynamic reserve calculation.
- Risk evaluation and supervisory state machine.
- Priority-based secondary-load management.
- Event logging, local HMI/API and remote alerts as later interface layers.

### Outside Grid Shield
- Fast inverter voltage/frequency regulation.
- MPPT control loops.
- BMS cell-level protection and contactor decisions.
- Hardware overcurrent, overvoltage, undervoltage and thermal protection.
- Generator protection and ATS transfer logic.
- Any modification of closed OEM firmware.

Native device protections always retain authority. Grid Shield must never bypass, weaken or override OEM protections. The supervisor is not a safety-rated protection relay.

### Fail-safe requirements
- Loss/staleness of forecast, SoC, power or communications must be detected explicitly.
- Invalid or stale inputs must not create an aggressive new shedding command.
- Define and test an installation-specific de-energized/energized safe state for each output; do not assume that “hold last command” is universally safe.
- Include command timeout, acknowledgement, debounce, hysteresis, minimum on/off dwell times, watchdog, restart recovery and manual override.
- Reconnection must be staged and rate-limited to avoid inrush, overload and repeated cycling.
- Hardware output default state, isolation, relay/contactor ratings, interlocks, emergency stop and independent protection require engineering review before energizing a real feeder.
- Shadow mode is the default until acceptance tests are passed.

## 5. Functional architecture

1. **Acquisition layer:** adapters for the actual OEM interfaces and external meters; Modbus RTU/TCP, CAN or digital I/O only when the hardware exposes a documented compatible interface. Use isolated RS-485/IO where required. Normalize units, timestamps, quality flags and device identity.
2. **State layer:** compute a consistent site snapshot: PV power, battery voltage/current/SoC/temperature, charge/discharge power, load and feeder powers, operating mode, estimated usable energy and data-quality state. Do not infer unavailable SoC or battery limits as measured facts.
3. **Forecast interface:** consume versioned probabilistic PV forecasts with issue time, valid time, horizon, units, site identifier, model version, quantiles and quality/calibration metadata. Reject incompatible or stale forecasts.
4. **Demand layer:** begin with persistence/moving-average and configurable schedules; only add more complex predictors if they improve performance on held-out data.
5. **Decision engine:** calculate reserve/risk and select a feasible action under battery and site constraints. Start with an interpretable rule-based baseline; evaluate optimization or MPC only if the added complexity produces measurable benefit.
6. **Supervisory state machine:** NORMAL, WATCH, PRE-ALERT, SHED_STAGE_n, RECOVERY, MANUAL_OVERRIDE, DEGRADED and FAIL_SAFE (exact transitions and actions to be specified and tested).
7. **Actuation layer:** command only configured secondary feeders through isolated outputs/remote I/O, with command/feedback verification. No direct BMS/MPPT/inverter setpoint writes in MVP.
8. **Observability:** append-only event records, telemetry history, decision explanations, local offline operation and exportable experiment datasets.

## 6. Core mathematical model to implement and validate

Use a discrete time step \(\Delta t\), configurable horizon \(H\), and feeder index \(m\).

Energy balance:
\[
P_{pv}(k)+P_{dis}(k)+P_{grid}(k)+P_{dg}(k)
=P_{ch}(k)+P_{crit}(k)+\sum_m u_m(k)P_{sec,m}(k)+P_{loss}(k)+P_{curt}(k).
\]
For islanded mode, \(P_{grid}=0\); for no-generator mode, \(P_{dg}=0\). Avoid double counting charge/discharge and load powers.

Battery state:
\[
E_{k+1}=E_k+\eta_{ch}P_{ch,k}\Delta t-
\frac{P_{dis,k}\Delta t}{\eta_{dis}},
\quad SoC_k=E_k/E_{usable,k}.
\]
Enforce OEM/BMS limits for SoC, voltage, current, temperature, charge/discharge power and mutually exclusive charge/discharge. The model must represent usable rather than nominal capacity when justified by source data.

For forecast quantile \(q\), compute the cumulative predicted energy deficit over the reserve horizon using load forecasts and PV quantile trajectories. A preliminary reserve relation is:
\[
E_{reserve}(k)=E_{min,BMS}+\max\left(0,\sum_{j=k+1}^{k+H_r}
(P_{crit,j}-P_{pv,q,j})\Delta t\right),
\]
with consistent efficiency, unit conversion, usable-energy and generator/grid availability corrections. Convert this to a bounded reserve SoC target. This is an initial formulation, not a validated final algorithm; account for charge/discharge efficiency, forecast dependence, load uncertainty, inverter limits and energy already stored.

Decision variables include feeder connection \(u_m\in\{0,1\}\), subject to priority, dwell-time, switching-count and minimum-service constraints. A candidate multiobjective cost can penalize critical unserved energy overwhelmingly, then secondary unserved energy weighted by priority, switching, diesel use (when measured), battery throughput/degradation proxy and operational cost. Do not claim zero critical LPSP as a guaranteed outcome; evaluate it statistically under specified scenarios.

Battery degradation: start with transparent throughput/C-rate/SoC exposure proxies; calibrate against the actual battery chemistry and OEM/independent cycle-life data before converting proxies into lifetime or monetary claims.

## 7. Research question and contribution

Research question: Under variable and uncertain PV generation, does an adaptive reserve policy using calibrated probabilistic solar forecasts reduce critical-load loss-of-power-supply probability and avoid unnecessary secondary-load shedding compared with fixed-SoC and deterministic-forecast baselines, while respecting battery limits and limiting switching?

Hypothesis: on held-out weather/load scenarios, forecast-informed adaptive reserve management provides a statistically measurable reduction in critical unserved energy or improves the trade-off between critical continuity and secondary energy shed, compared with credible fixed-rule and deterministic baselines.

Potential contribution: a reproducible mapping from calibrated PV predictive distributions to dynamic reserve and priority-based supervisory actions, including explicit forecast-quality degradation, communication faults and fail-safe behavior. Novelty must be established by literature review; applying quantiles or MPC alone is not a novelty claim.

## 8. Required experimental baselines and scenarios

Baselines:
- Native/reactive protection behavior, modeled faithfully from device documentation.
- Fixed SoC reserve and fixed threshold load-shedding rules.
- Deterministic forecast policy using median/central PV prediction.
- Probabilistic fixed-quantile reserve.
- Proposed adaptive probabilistic policy.
- Optional optimization/MPC variant only after simpler baselines are working.

Scenarios:
- Clear-sky day.
- Rapid cloud transitions.
- Intermittent solar.
- Consecutive low-solar days.
- High and sustained demand.
- Demand forecast errors and abrupt load changes.
- PV forecast bias, under-dispersion and over-dispersion.
- Stale/missing forecast, sensor dropout, communication delay, packet loss, clock drift and controller restart.
- Different synthetic critical/secondary load compositions and priority weights.
- Grid-connected, islanded and diesel-backed operating modes where supported by the plant model.

Metrics:
- Critical energy not served (kWh), critical LPSP and interruption duration/count.
- Secondary energy shed (kWh), service availability and false-shed rate.
- Reserve violations and time below target.
- Battery throughput, C-rate, SoC/temperature exposure and validated degradation indicators.
- Diesel energy/fuel only where a defensible fuel model or measured data exists.
- Switching count, chattering, response/decision latency, missed deadlines and communication availability.
- Forecast calibration/coverage and probabilistic scores, not just point error.
- Robustness and confidence intervals across independent days/sites/scenarios.

Do not set arbitrary success claims such as LPSP=0 or a fixed 120 ms controller loop without linking them to the actual control timescale and plant requirements. Reserve/dispatch decisions are minutes-scale; hardware protection remains local and much faster.

## 9. Digital twin decision

No full real-time digital twin is required for the MVP. Build a parameterized plant simulation and SIL/HIL environment first. It must reproduce the energy balance, battery constraints, PV profiles, load feeders, generator/grid availability, relay I/O and communication faults sufficiently for the questions being tested.

A later digital twin is a conditional investment only if telemetry synchronization, online parameter estimation and virtual-state prediction demonstrably improve decisions, diagnostics or lifecycle value beyond a calibrated simulator and live state estimator. Do not use the term “digital twin” for an offline simulation.

## 10. Embedded implementation sequence

Phase 0 — hardware/interface discovery:
- Inventory exact manufacturer, model, firmware, electrical ratings, protocols, register maps, sampling rates and access restrictions for PV/MPPT, BMS, inverter, meters, loads, relays/contactors and generator/ATS if present.
- Mark every signal as measured, derived, forecast or unavailable.
- Define electrical isolation, voltage/current domains, grounding, protection, output polarity and safe state.

Phase 1 — architecture and software contracts:
- Specify normalized telemetry schemas, units, timestamps, quality flags and versioned forecast interface.
- Define module boundaries, configuration schema, state machine, event schema and error taxonomy.
- Keep control logic hardware-independent and testable on a host computer.

Phase 2 — simulation/SIL:
- Implement a parameterized PV+BESS+load feeder model and scenario generator.
- Implement reserve baseline, demand baseline and rule-based shedding.
- Implement deterministic replay, metrics and experiment manifests.

Phase 3 — embedded controller, read-only:
- Implement acquisition adapters, buffering, local persistence, data-quality checks and watchdog.
- Run state estimation and prediction with outputs disabled.
- Add diagnostics, command simulation and shadow-mode logs.

Phase 4 — actuation/HIL:
- Add isolated digital outputs/remote I/O and feedback verification.
- Test interlocks, debounce, dwell times, staged reconnection, manual override, reset and every fault transition against a real-time or suitable HIL plant.
- Verify thermal/electrical ratings and fail-safe output state.

Phase 5 — controlled field pilot:
- Run shadow mode first and compare proposed actions against operator decisions and plant outcomes.
- Enable only approved secondary feeders after independent electrical safety review and acceptance tests.
- Log all overrides and incidents; rollback must be immediate and local.

## 11. Commercial model and customer discovery

Initial buyer hypothesis: PV/BESS integrators, microgrid operators and owners/operators of remote productive or infrastructure sites where interruptions or diesel consumption have a measurable cost. Potential segments include telecom sites, remote industrial/agricultural facilities, isolated communities and critical-service installations. These are hypotheses, not validated customers.

Likely offer: site assessment/integration fee plus embedded controller and annual monitoring/support subscription. Validate buyer, budget owner, current alternative, downtime/energy cost, installation count, integration burden, procurement route, willingness to pay and service requirements through interviews and paid-pilot offers before setting prices. Do not extrapolate market size or ROI from academic LCOE examples.

## 12. Researcher development path and deliverables

1. Energy-system and BESS modeling → tested balance and battery constraint model.
2. Probabilistic forecasting and calibration → forecast contract, quantile reliability and calibration report.
3. Load estimation and uncertainty → reproducible demand profiles and error model.
4. Supervisory control/optimization → fixed-rule, deterministic and probabilistic policies.
5. Embedded systems/instrumentation → Modbus/CAN/IO adapters, logging, watchdog and fault injection.
6. SIL/HIL experimental methods → test harness, traces, reproducible scenarios and verification report.
7. Scientific method → preregistered hypothesis, ablation, statistical comparison, limitations and manuscript.

## 13. Repository implementation rules

- Treat this document as the product direction and engineering charter, not proof of implemented functionality.
- First inspect the existing package and migration status. Reuse architecture and code where justified; do not break the existing solar forecasting pipeline or rename namespaces casually.
- Keep Grid Shield modules separate from forecasting provider/model internals. Integrate through a stable forecast contract.
- Use typed domain models, explicit units, configuration validation, dependency injection/ports-adapters where consistent with the existing project, deterministic tests and documented interfaces.
- No hardware-specific register addresses, pin assignments, voltage/current thresholds or output polarities may be invented. They must come from the actual equipment documentation and field inventory.
- No live actuation enabled by default. Simulation and shadow mode first.
- Every feature must have unit tests; core control decisions require scenario/integration tests and fault-injection tests.
- Preserve existing datasets, trained model artifacts, notebook lineage and research outputs.
- Update README/status documentation whenever implementation state changes. Mark each capability as planned, implemented, tested in simulation, tested in HIL or field validated.
- Do not claim tests, builds, firmware deployment, HIL or hardware integration unless actually executed and their evidence is recorded.

## 14. Immediate next engineering task

Do not start by writing a speculative full firmware stack. First produce:
1. Existing-repository audit and status map.
2. Grid Shield system context diagram and functional block diagram.
3. Hardware/interface inventory template with measured/derived/forecast classification.
4. Telemetry and probabilistic-forecast data contracts.
5. State-machine transition table including failure states.
6. Simulation plant model specification and first deterministic scenario.
7. A prioritized implementation backlog with acceptance tests.

Then implement the host-side, hardware-independent supervisory core and its tests before selecting the embedded target or binding to actual hardware.

**North star:** Build and validate a predictive supervisory controller that preserves prioritized loads in existing PV+BESS installations under solar uncertainty. The product is Grid Shield. The immediate work is the embedded system and its reproducible simulation/HIL foundation. Do not reopen product ideation unless evidence falsifies this direction.
