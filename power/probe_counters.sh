#!/bin/bash
# Which power counters exist on this node, and can I read them as a normal user?
# Run it ON THE COMPUTE NODE (inside an srun shell on node002), not on the login node.
#
#   bash power/probe_counters.sh | tee probe_$(hostname -s).md
#
# It changes nothing. Every check prints OK, MISSING (not there) or DENIED (there, but
# not readable for you). The DENIED lines are what you ask the administrator for
# (see power/admin_request.md).
set -u
ok()      { printf '| %-34s | OK      | %s |\n' "$1" "$2"; }
missing() { printf '| %-34s | MISSING | %s |\n' "$1" "$2"; }
denied()  { printf '| %-34s | DENIED  | %s |\n' "$1" "$2"; }
head3()   { printf '\n## %s\n\n| check | result | detail |\n|---|---|---|\n' "$1"; }
have()    { command -v "$1" >/dev/null 2>&1; }
# try CMD...: OK with the first output line, or DENIED with the error
try() {
  local name=$1; shift
  local out
  if out=$("$@" 2>&1); then ok "$name" "$(echo "$out" | head -1 | cut -c1-90)"
  else denied "$name" "$(echo "$out" | head -1 | cut -c1-90)"; fi
}
# file NAME PATH: readable?
file() {
  if [ ! -e "$2" ]; then missing "$1" "$2"
  elif out=$(head -c 200 "$2" 2>&1); then ok "$1" "$2 = $(echo "$out" | head -1 | cut -c1-50)"
  else denied "$1" "$2 ($(ls -l "$2" 2>/dev/null | awk '{print $1, $3, $4}'))"; fi
}

echo "# Power counter probe: $(hostname -s), $(date -Is)"
echo
echo "User: $(id -un), groups: $(id -Gn)"
echo "Kernel: $(uname -r)"
echo "CPU: $(lscpu 2>/dev/null | awk -F: '/Model name/{gsub(/^ +/,"",$2); print $2; exit}'), $(nproc) logical CPUs, $(lscpu 2>/dev/null | awk -F: '/Socket\(s\)/{gsub(/ /,"",$2); print $2}') sockets"

head3 "1. Kernel drivers"
for m in amdgpu amd_energy amd_hsmp k10temp amd_pstate intel_rapl_common intel_rapl_msr ipmi_si ipmi_devintf acpi_power_meter msr; do
  if [ -d "/sys/module/$m" ]; then ok "module $m" "loaded"; else missing "module $m" "not loaded"; fi
done

head3 "2. GPU side: sysfs sensors of the amdgpu driver (fast, no tool needed)"
n=0
for d in /sys/class/hwmon/hwmon*; do
  [ "$(cat "$d/name" 2>/dev/null)" = "amdgpu" ] || continue
  n=$((n + 1))
  dev=$(basename "$(readlink -f "$d/device")")
  for f in power1_average power1_input freq1_input temp1_input; do
    [ -e "$d/$f" ] && file "amdgpu $dev $f" "$d/$f"
  done
done
[ "$n" -eq 0 ] && missing "amdgpu hwmon" "no hwmon device named amdgpu"
for f in /sys/class/drm/card*/device/gpu_busy_percent; do
  [ -e "$f" ] && file "gpu_busy_percent" "$f"
done
echo
echo "Units: power in microwatts, freq in Hz. On an APU, check in README step 1 whether"
echo "this power is the GPU part or the whole socket."

head3 "3. GPU side: vendor tools"
if have amd-smi; then
  try "amd-smi version" amd-smi version
  try "amd-smi list" amd-smi list
  try "amd-smi metric -p (power)" amd-smi metric -p
  try "amd-smi metric -c (clock)" amd-smi metric -c
  try "amd-smi metric -p --json" amd-smi metric -p --json
else missing "amd-smi" "not in PATH (try: module avail rocm; ls /opt/rocm*/bin)"; fi
if have rocm-smi; then try "rocm-smi --showpower" rocm-smi --showpower
else missing "rocm-smi" "not in PATH"; fi

head3 "4. CPU side: energy counters (RAPL)"
n=0
for d in /sys/class/hwmon/hwmon*; do
  [ "$(cat "$d/name" 2>/dev/null)" = "amd_energy" ] || continue
  n=$((n + 1))
  for f in "$d"/energy*_input; do
    label=$(cat "${f%_input}_label" 2>/dev/null)
    case "$label" in Esocket*) file "amd_energy $label" "$f";; esac
  done
  ok "amd_energy per-core counters" "$(ls "$d"/energy*_input 2>/dev/null | wc -l) energy files in $d"
done
[ "$n" -eq 0 ] && missing "amd_energy hwmon" "driver not loaded (it is out of tree on recent kernels)"
n=0
for f in /sys/class/powercap/*/energy_uj; do
  [ -e "$f" ] || continue
  n=$((n + 1))
  file "powercap $(cat "$(dirname "$f")/name" 2>/dev/null)" "$f"
done
[ "$n" -eq 0 ] && missing "powercap RAPL" "no /sys/class/powercap/*/energy_uj"
file "perf_event_paranoid" /proc/sys/kernel/perf_event_paranoid
if have perf; then
  ev=$(perf list 2>/dev/null | grep -o 'power/energy-[a-z]*/' | sort -u | tr '\n' ' ')
  if [ -n "$ev" ]; then
    try "perf stat power/energy-pkg/" perf stat -a -e power/energy-pkg/ -x, sleep 1
    ok "perf power events" "$ev"
  else missing "perf power events" "perf list shows no power/energy-* event"; fi
else missing "perf" "not in PATH"; fi
file "MSR device (cpu0)" /dev/cpu/0/msr
file "HSMP device (socket power)" /dev/hsmp
if have amd-smi; then
  cpuopts=$(amd-smi metric --help 2>&1 | grep -i -E 'cpu|core' | head -5 | tr '\n' ' ' | cut -c1-90)
  ok "amd-smi CPU options" "${cpuopts:-none listed in amd-smi metric --help}"
fi

head3 "5. Whole node: BMC and Slurm"
file "IPMI device" /dev/ipmi0
if have ipmitool; then
  try "ipmitool dcmi power reading" ipmitool dcmi power reading
  try "ipmitool sdr type 'Power Supply'" ipmitool sdr type "Power Supply"
else missing "ipmitool" "not in PATH"; fi
for d in /sys/class/hwmon/hwmon*; do
  case "$(cat "$d/name" 2>/dev/null)" in power_meter*|acpi_power_meter*) file "ACPI power meter" "$d/power1_average";; esac
done
if have scontrol; then
  scontrol show config 2>/dev/null | grep -E -i 'AcctGatherEnergyType|AcctGatherNodeFreq|JobAcctGatherType|JobAcctGatherFrequency|ProctrackType|TaskPlugin |SuspendProgram|ResumeProgram|PreemptMode' | while IFS= read -r line; do
    ok "slurm config" "$(echo "$line" | tr -s ' ')"
  done
  ok "slurm node power" "$(scontrol show node "$(hostname -s)" 2>/dev/null | grep -o -E '(CurrentWatts|AveWatts|ConsumedJoules|Gres)=[^ ]*' | tr '\n' ' ')"
  ok "slurm partition" "$(scontrol show partition "${SLURM_JOB_PARTITION:-amd}" 2>/dev/null | grep -o -E '(OverSubscribe|PreemptMode|MaxTime)=[^ ]*' | tr '\n' ' ')"
else missing "scontrol" "not in PATH"; fi

head3 "6. Evidence that the hardware is really idle"
file "cpuidle driver" /sys/devices/system/cpu/cpuidle/current_driver
if [ -d /sys/devices/system/cpu/cpu0/cpuidle ]; then
  ok "cpuidle states of cpu0" "$(cat /sys/devices/system/cpu/cpu0/cpuidle/state*/name 2>/dev/null | tr '\n' ' ')"
  file "cpuidle residency (time)" "$(ls -d /sys/devices/system/cpu/cpu0/cpuidle/state* | tail -1)/time"
else missing "cpuidle" "no cpuidle directory"; fi
file "cpufreq driver" /sys/devices/system/cpu/cpu0/cpufreq/scaling_driver
file "cpufreq governor" /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
for f in /sys/class/drm/card*/device/pp_dpm_sclk; do
  [ -e "$f" ] && ok "GPU clock levels" "$f: $(tr '\n' ' ' < "$f" | cut -c1-70)" && break
done
for f in /sys/class/drm/card*/device/power_dpm_force_performance_level; do
  [ -e "$f" ] && file "GPU performance level" "$f" && break
done

echo
echo "## Next"
echo
echo "1. Every DENIED line: copy it into power/admin_request.md and send the request."
echo "2. python power/power_sampler.py --list        (what the sampler will record)"
echo "3. python power/power_sampler.py --rate-test   (how often each counter updates)"
