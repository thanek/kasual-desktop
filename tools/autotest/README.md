# Behavioral suite on virtual machines

`autotest.sh` runs the [behavioral suite](../../tests/behavioral/README.md) unattended on
a set of libvirt VMs, one VM at a time and one desktop account after another. For each
account it logs the account in through the display manager's autologin, launches the
installed Kasual Desktop with the test API (`tests_behav.sh prepare --installed`), runs
the scenarios (`tests_behav.sh run`) and collects the results on the host.

The VMs and accounts are not part of the repository: each developer describes their own
in `autotest.conf`.

## The flow

1. `make` builds the deb, rpm and Arch packages into `build/autotest-dist` (skipped with
   `--no-build`).
2. The packages go to `SHARE_HOST/dist`, and what the VMs run from the working tree to
   `SHARE_HOST/kasual-desktop`: `tests_behav.sh`, `tests/behavioral` and the guest scripts
   (`SOURCES_THE_GUEST_RUNS` in `vm.sh`). The harness imports Kasual Desktop's modules
   from the installed package, so harness and product come from the same build.
3. Each VM is started if needed, gets the package reinstalled (`--no-install` skips it)
   and goes through its accounts. A VM that was off is powered off afterwards.
4. Before each login every session on the seat is ended, also the one the VM booted into.
   GDM answers a session that closes late with a login screen, which takes the seat from
   the tested account and the input devices with it: `/dev/uinput` stops opening, or a
   Steam started then finds no pad.

`SHARE_HOST/kasual-desktop` and `SHARE_HOST/dist` belong to the autotest and are
overwritten on each run; anything else in `SHARE_HOST` stays.

## Host

- libvirt with the VMs in `LIBVIRT` (default `qemu:///session`) on the bridge of the
  system network `default` (`virbr0`); `virtnetworkd.service` enabled.
- If firewalld runs, `virbr0` has to stay in the `libvirt` zone, otherwise the VMs get no
  DHCP after a host reboot:
  `sudo firewall-cmd --permanent --zone=libvirt --add-interface=virbr0`.
- `nfpm`, `rsync`, `ssh` with key access to every VM, as `ADMIN` and as every test account.

## Each VM

- `SHARE_HOST` shared with the VM (e.g. virtiofs) and mounted at `SHARE_GUEST`.
- `ADMIN`: an account with sudo. `./unlock-sudo.sh` makes it passwordless, once per VM.
- One account per desktop to test, named after its session: `kde`, `gnome`, `sway`,
  `hyprland`, `cosmic`, `cinnamon`. Another name needs its sessions in `SESSIONS`.
- A display manager the autologin knows: plasmalogin, SDDM, GDM or LightDM.
- The installed suite dependencies of `tests/behavioral` (Steam and the games its
  scenarios name).
- Notification daemons other than the desktop's own (mako, dunst, swaync) disabled on the
  KDE, GNOME and COSMIC accounts: they take over `org.freedesktop.Notifications`.

## Configuration

```sh
cp tools/autotest/autotest.conf.example tools/autotest/autotest.conf
```

| Variable | Meaning |
| --- | --- |
| `SHARE_HOST` | folder on the host the VMs see |
| `SHARE_GUEST` | the same folder inside the VMs |
| `ADMIN` | account with sudo on every VM |
| `VMS` | `libvirt-domain:ssh-host` pairs, in testing order |
| `ACCOUNTS` | accounts tested on every VM |
| `VM_ACCOUNTS[domain]` | accounts of one VM, when they differ from `ACCOUNTS` |
| `SESSIONS[account]` | Wayland sessions (`/usr/share/wayland-sessions/*.desktop`) of an account, the first one present wins |

In the example, `fedora` tests the common accounts plus `cinnamon`, `ubuntu` only some of
them and `mint` nothing but `cinnamon`; a VM without its own entry tests `ACCOUNTS`.

`autotest.conf` is a bash file read after the defaults in `config.sh`, so it can also
change the timeouts and the libvirt settings. `KD_AUTOTEST_CONFIG` points at another file.

## Running

```sh
tools/autotest/autotest.sh --full
tools/autotest/autotest.sh --vm fedora --accounts kde,gnome -- pointer_hiding
tools/autotest/autotest.sh --full -- --shuffle
tools/autotest/autotest.sh --help
```

With `--shuffle` each account draws an order of its own, printed at the top of the
scenarios' output in its `run.log`.

Results land in `tools/autotest/results/<date>/`.
