"""16-A58/A59, accepted events at settled inputs. Not a physical pulse generator."""


def window(samples):
    active = seen = previous = fault = False
    result = []
    for first, request, mono, allow in samples:
        # first is a single start event from the CPU write phase, not a WEQ edge.
        if first:
            fault |= bool(previous)
            seen = False
            if not active:
                active = bool(allow and not fault)
        if request and not previous and seen:
            fault = True
        seen |= bool(request)
        previous = request
        active = active and request and mono
        result.append(int(active))
    return result, fault


def select(region, cpu, stopped, released, grant, connected, mode, rd, sw, ew, ok, *, stuck=None):
    """Admission only. Hold accepted owner/address until the effective pulse closes.
    stuck: 0 = EEPROM WE_n low, 1 = SRAM WE_n low. Feedback assumed at the pin.
    """
    ok = ok and stuck is None  # All WE pins high before admission
    run = ok and cpu and not (grant or stopped or released)
    load = ok and grant and stopped and released and connected and not cpu
    read = rd and not (sw or ew)
    program = region == 0
    data = region == 1
    ewr = program and load and mode and ew and not (rd or sw)
    swr = data and run and sw and not (rd or ew)
    e_we_n = not (ewr or stuck == 0)
    s_we_n = not (swr or stuck == 1)
    e_oe = program and read and (run or (load and not mode)) and e_we_n
    s_oe = data and read and run and s_we_n
    e_ce_n = not (e_oe or ewr)
    s_ce_n = not (s_oe or swr)
    return list(map(int, (e_oe, s_oe, not (s_ce_n or s_we_n), not (e_ce_n or e_we_n))))
