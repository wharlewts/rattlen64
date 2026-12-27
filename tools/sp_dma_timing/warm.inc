    // Experimental warm entry. Prime the same image to EMUX exit, then
    // retain the entire machine, including RDRAM and the RCP. Re-enter
    // IPL3 with IPL2 register inputs. NMI timing and retained state UNPINNED.
    let entry = n64.cpu;
    let mut primer = 0usize;
    while primer < max_cycles && !n64.emux_exit {
        n64.step();
        primer = primer.wrapping_add(1);
    }
    if !n64.emux_exit {
        println!("NEMU64_ERROR warm_primer_budget");
        return;
    }
    n64.emux_log.clear();
    n64.bus.isv_log.clear();
    n64.emux_exit = false;
    n64.cpu = entry;
    n64.cpu.gpr[21] = 1;
    n64.cop0.status = config.status_init;
    n64.pending_load = 0;
    n64.decoded_valid = false;
    n64.pif.ram[37] |= 2;
    n64.bus.pif_ram = n64.pif.ram;
    for i in 0usize..4096 {
        if i < n64.bus.rom.len() && i < n64.bus.sp_dmem.len() {
            n64.bus.sp_dmem[i] = n64.bus.rom[i];
        }
    }
    println!("RATTLEN64_WARM_PRIMER steps={}", primer);
