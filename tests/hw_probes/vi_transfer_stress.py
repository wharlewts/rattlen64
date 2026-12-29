"""Post-hoc challenges to the MClock reconstruction. No model interventions."""
from vi_phase_check import PANEL
from vi_transfer import PLAN,geometry,variants
from vi_transfer_model import run,service
from audit_pair import require


def old_checks():
    baseline = service.loads.read(service.ARCHIVE)["entries"].values()
    shifted = service.loads.read(PANEL)["entries"].values()
    count = 0
    for seed,trace,total in [*baseline,*(row for group in shifted for row in group)]:
        snapshots,cost,_ = run(seed,0x010c02ec)
        require(snapshots==trace and service.guest(cost[1])==total,"older trace mismatch")
        count += 1
    return count


def perturbations():
    """Count trace and sum changes over 12 profile/schedule pairs x four delays."""
    plan = service.loads.read(PLAN)
    for field,name in ((4,"line"),(8,"VI accumulator")):
        for change in (-9,-1,1,9):
            changed = total = 0
            for _,case,_,key in variants():
                for row in plan["targets"][key][:4]:
                    seed,before,original = row["observed"]
                    other = seed.copy()
                    other[field] += change
                    after,cost,_ = run(other,geometry(case))
                    changed += after != before
                    total += service.guest(cost[1]) != original
            yield name,change,changed,total


if __name__ == "__main__":
    print("Earlier controls and interventions",old_checks())
    for name,change,changed,total in perturbations():
        print(name,change,changed,total)
