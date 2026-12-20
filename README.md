# Service centre queue simulation

How could a student service centre reduce waiting times during an 08:00–16:30 working day? These three Python simulations compare a common queue, faster service for routine requests and a separate appointments desk.

| Scenario | Staffing | Model assumption |
| --- | --- | --- |
| [Baseline](Version%201%20S1.py) | 2 | Shared queue |
| [Fast track](Version%204%20S%204.py) | 2 | 30% of visits take two minutes on average instead of six |
| [Appointments](Version%205%20S%205.py) | 2 + 1 | 30% of arrivals use an additional dedicated desk |

The appointments scenario adds capacity. A reduction in waiting time cannot be attributed to queue separation alone. To compare changes at fixed staffing, start with the baseline and fast track.

## Run locally

Use Python 3 with [SimPy](https://simpy.readthedocs.io/) and [Matplotlib](https://matplotlib.org/). From this folder, run the following in a virtual environment.

```sh
python -m pip install simpy matplotlib
python "Version 1 S1.py"
python "Version 4 S 4.py"
python "Version 5 S 5.py"
```

Close each plot window to advance. For a terminal-only run, set the environment variable `MPLBACKEND=Agg` first. Figures are saved under `~/Downloads/simpy_outputs`. Script comments and output labels are in Swedish.

## Reading the results

The scripts run 40 replications with a fixed starting seed. Compare mean waits and 95% confidence intervals for the morning, lunch and afternoon periods. Inspect the arrival-time scatter plots for short peaks that an average can hide. These are simulated visits, so the results depend on the assumed arrival rates and service times.
