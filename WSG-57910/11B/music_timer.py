"""Windows music scheduler. QPC deadlines in ns, one reusable high-resolution timer."""
import ctypes as ct
from ctypes import wintypes as wt
from contextlib import contextmanager, ExitStack
from time import perf_counter_ns as clock


def api(dll, name, result, *types):
    f = getattr(dll, name)
    f.argtypes = types
    f.restype = result
    return f


@contextmanager
def music_timer():
    # No periodic callbacks, no background Python threads and no process-wide realtime priority.
    kernel = ct.WinDLL('kernel32', use_last_error=True)
    av = ct.WinDLL('avrt', use_last_error=True)
    create = api(kernel, 'CreateWaitableTimerExW', wt.HANDLE,
                 ct.c_void_p, wt.LPCWSTR, wt.DWORD, wt.DWORD)
    arm = api(kernel, 'SetWaitableTimer', wt.BOOL, wt.HANDLE,
              ct.POINTER(ct.c_longlong), wt.LONG, ct.c_void_p, ct.c_void_p, wt.BOOL)
    wait = api(kernel, 'WaitForSingleObject', wt.DWORD, wt.HANDLE, wt.DWORD)
    close = api(kernel, 'CloseHandle', wt.BOOL, wt.HANDLE)
    register = api(av, 'AvSetMmThreadCharacteristicsW', wt.HANDLE,
                   wt.LPCWSTR, ct.POINTER(wt.DWORD))
    revert = api(av, 'AvRevertMmThreadCharacteristics', wt.BOOL, wt.HANDLE)
    with ExitStack() as stack:
        handle = create(None, None, 2, 0x100002)  # HIGH_RESOLUTION, SYNCHRONIZE | MODIFY_STATE
        if not handle:
            raise ct.WinError(ct.get_last_error())
        stack.callback(close, handle)
        index = wt.DWORD()
        task = register('Pro Audio', ct.byref(index))
        if not task:
            raise ct.WinError(ct.get_last_error())
        stack.callback(revert, task)
        due = ct.c_longlong()
        ptr = ct.pointer(due)

        def until(deadline):
            guard = 3_000_000 if deadline-clock() > 10_000_000 else 750_000
            while True:
                left = deadline - clock()
                if left <= 0:
                    return
                if left > guard+50_000:
                    # Negative 100 ns units. Wake just before the edge and trim against QPC.
                    due.value = -(min(500_000_000,left - guard) // 100)
                    if not arm(handle, ptr, 0, None, None, False):
                        raise ct.WinError(ct.get_last_error())
                    status = wait(handle, 1000)
                    if status == 258:
                        raise TimeoutError('music timer did not wake within 1s')
                    if status != 0:
                        raise ct.WinError(ct.get_last_error())
        yield until


if __name__ == '__main__':
    with music_timer() as until:
        errors = []
        start = clock()
        for i in range(1, 2001):
            target = start + i * 2_000_000
            until(target)
            errors.append(clock()-target)
    errors.sort()
    print('QPC / Windows HIGH_RESOLUTION / MMCSS Pro Audio, 2000 events at 2 ms')
    print('wake lateness us median/p99/max', *(round(errors[i]/1000, 2) for i in (999,1979,-1)))
    print('over 1ms', sum(e>1_000_000 for e in errors))
