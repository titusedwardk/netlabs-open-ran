# Building an Open RAN 5G Standalone Testbed

### From bare machines to phones making VoNR calls on your own private network, with a near-RT RIC

*netLabs!UG*

This book is a build manual. Follow it in order, copy the commands exactly, and pass every **Check** before you
move on. Each chapter explains what you are doing, why, and what went wrong for us when we did it another way.

**Before anything else:** clone this repository to `~/netlabs-ug-5g` (see the top-level README), then read [Chapter 0](00-before-you-begin.md), copy [`book/lab.env`](lab.env) to `~/lab.env` on
every machine, and `source ~/lab.env` in every terminal. Section 0.2 shows how to use either the extracted checkout or its offline Git bundle. The chapter helpers are in [`book/tools/`](tools/).

**In a hurry?** The [crash course](crash-course/00-start-here.md) is a short book (about 50 pages) that takes you
from the mental model to a working simulated 5G SA network in two days, shows where the CU, DU and RU run in this
system, and points into this manual for every detail.

## Contents

| # | Chapter | You will have at the end |
|---|---|---|
| 0 | [`00-before-you-begin.md`](00-before-you-begin.md) | conventions, `lab.env`, AI-agent rules, safety |
| 1 | [`01-architecture-and-planning.md`](01-architecture-and-planning.md) | a design, an address plan and a shopping list |
| 2 | [`02-lab-foundation.md`](02-lab-foundation.md) | hardened machines and a Kubernetes cluster |
| 3 | [`03-5g-core.md`](03-5g-core.md) | a running 5G core with subscribers |
| 4 | [`04-ran-software-and-rfsim.md`](04-ran-software-and-rfsim.md) | OAI built with our patches; an end-to-end PDU session over RF simulation |
| 5 | [`05-spectrum-survey-and-radio-planning.md`](05-spectrum-survey-and-radio-planning.md) | a measured, quiet carrier and the cell parameters for it |
| 6 | [`06-physical-gnb-on-any-sdr.md`](06-physical-gnb-on-any-sdr.md) | a cell on air |
| 7 | [`07-software-ue-self-test.md`](07-software-ue-self-test.md) | a software UE registered and pinging through your cell in all three test modes |
| 8 | [`08-sims-and-commercial-handsets.md`](08-sims-and-commercial-handsets.md) | real phones attached with data |
| 9 | [`09-ims-vonr-vinr-and-sms.md`](09-ims-vonr-vinr-and-sms.md) | voice and video calls and SMS between phones |
| 10 | [`10-oran-near-rt-ric-and-e2.md`](10-oran-near-rt-ric-and-e2.md) | E2 telemetry and xApps |
| 11 | [`11-multi-site-and-high-availability.md`](11-multi-site-and-high-availability.md) | more gNB sites and a core that survives a node loss |
| 12 | [`12-operations-monitoring-and-troubleshooting.md`](12-operations-monitoring-and-troubleshooting.md) | dashboards, alerts, backups and a fault playbook |

**Appendices**

- [`appendix-a-patch-series.md`](appendix-a-patch-series.md) gives the OAI patch series and what each change fixes.
- [`appendix-b-symptom-index.md`](appendix-b-symptom-index.md) maps symptoms to causes, checks and fixes.
- [`appendix-c-glossary.md`](appendix-c-glossary.md) defines the terms and abbreviations.
- [`appendix-d-bill-of-materials.md`](appendix-d-bill-of-materials.md) lists the equipment needed for each test mode.
- [`appendix-e-worksheets.md`](appendix-e-worksheets.md) provides templates for plans, checks and test records.

**Crash course** (`crash-course/`): [Lesson 0](crash-course/00-start-here.md) start here ·
[1](crash-course/01-the-big-picture.md) the big picture, CU/DU/RU ·
[2](crash-course/02-lab-in-a-day.md) the lab in a day ·
[3](crash-course/03-core-and-first-subscriber.md) core and first subscriber ·
[4](crash-course/04-gnb-and-ue-in-simulation.md) gNB and UE in simulation ·
[5](crash-course/05-real-radio-sim-and-phone.md) real radio, SIM and phone ·
[6](crash-course/06-oran-ric-and-xapp.md) RIC, E2 and an xApp ·
[7](crash-course/07-calls-sites-and-operations.md) calls, sites and operations ·
[8](crash-course/08-cheat-sheets.md) cheat sheets.

## Reading the book

The Markdown is the source, and GitHub renders it directly, figures included. Start from the contents table above.
