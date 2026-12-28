# Tasks

## 1. Setting [LOCAL]

- [x] 1.1 Set `kiosk_prefer_drm_renderer: true` in `ansible/inventory/group_vars/moonlight_clients.yml`, with a comment on the trial and on going back. Keep the role default `false`. Verify `scripts/validate.sh` passes (the render cases cover both values)
- [x] 1.2 Record the trial in HW-04 of `docs/implementation-plan.md`

## 2. Trial [HW]

- [x] 2.1 Deploy to the client and verify `GL_IS_SLOW=1` in `/etc/moonlightos/kiosk.env` and an active kiosk after the restart (2026-12-09)
- [x] 2.2 Confirm in a stream's log that Moonlight chose the DRM renderer (`journalctl -b -t moonlight-qt`, look for the `Renderer ... chosen` line), not the EGL fallback. Read 2026-12-28: the last streams of each boot since 2026-12-09 have `Renderer 'DRM' with 'VAAPI' backend chosen`
- [ ] 2.3 Use the client normally for at least two weeks. Record any freeze, with the end of `journalctl -b -1` and `-t moonlightos-debug-freeze`, and any stutter compared with EGL. 2026-12-09 to 2026-12-28: one hard freeze, on 2026-12-26 at 09:11 in idle, with nothing in the kernel log; details in the design of `add-hardware-watchdog`. Not done: stutter was not compared with EGL again. The owner ended the trial without it (2.4); the numbers of one stream are in HW-04
- [x] 2.4 Decide which renderer to keep, record it in HW-04 and in the comment of the setting, and archive this change. If the freezes stopped, plan an OpenSpec change that removes the temporary freeze diagnostics or turns them into a `base` role setting. 2026-12-28: the owner keeps DRM. The freezes did not stop, so the diagnostics stay
