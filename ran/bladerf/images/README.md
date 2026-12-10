# bladeRF firmware and FPGA images

The kit is pinned to bladeRF FX3 firmware **2.6.0** and the **hostedx40 0.16.0** FPGA image. These prebuilt
binaries are published by Nuand and are not stored in this repository. Fetch and verify them once on each RAN host:

```bash
bash "$KIT/ran/bladerf/images/fetch-images.sh"
```

The script downloads from nuand.com and checks the same SHA-256 values that `ran/bladerf/provision.py` pins,
so `provision.py`, `setup-bladerf.sh` and site enrolment find byte-identical files here. For an x115 board, add
`hostedx115-v0.16.0.rbf` from nuand.com and its hash to `PINNED` in `provision.py`.
