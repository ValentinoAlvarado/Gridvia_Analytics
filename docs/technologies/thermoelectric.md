# Thermoelectric technology

**Status: not implemented.**

The repository currently has only the technology package entry point and a YAML technology configuration. No fuel/boiler/turbine domain model, thermal-cycle solver, balance-of-plant model, emissions calculation, dispatch model, forecasting model, or scientific validation is claimed.

A future implementation must distinguish the actual conversion cycles and fuels. Fuel flow, heating value, steam/water flows, pressures, temperatures, thermal efficiency, load, active power, specific consumption, emissions and generated energy require cycle-specific units, energy balances, operating constraints and source validation. Do not force thermoelectric variables into the PV or wind schemas.
