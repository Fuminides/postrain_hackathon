"""Run a Halo trainer script with its weight-sync rendezvous working over IPv6 (Modal's i6pn, hand-off task H019).

    torchrun --nproc_per_node=1 ipv6_halo.py <script.py> <script args...>

Modal's private network between containers (i6pn) is IPv6 only, and Halo 1.3.0's weight-sync code is IPv4 only:
- `halo/weight_sync/clients/base.py` resolves the rollout server with `socket.gethostbyname`, which has no IPv6;
- `halo/weight_sync/transport/rendezvous.py` resolves the group address the same way and opens AF_INET sockets for
  the store's listener, the route probe and `is_local_address`.

Run 2 of H019 died there, in the engine preflight: `gaierror: [Errno -9] Address family for hostname not supported`.
This wrapper, used only on Modal, lets `gethostbyname` return an IPv6 literal unchanged and gives the rendezvous
module a `socket` whose AF_INET is AF_INET6. `pool.py` and `group.py` import `is_local_address` by name, but the
function looks `socket` up in the rendezvous module's globals, so the one replacement covers them. Everything else
already takes IPv6: torch's TCPStore client and server, NCCL (`NCCL_SOCKET_FAMILY=AF_INET6` with
`NCCL_SOCKET_IFNAME` on the i6pn interface) and the vLLM engine, which is only sent the address.
"""

import os
import runpy
import socket
import sys
import types

_gethostbyname = socket.gethostbyname


def gethostbyname(name: str) -> str:
    if ":" in name:  # an IPv6 literal (urlparse drops the brackets)
        return name
    try:
        return _gethostbyname(name)
    except socket.gaierror:
        return socket.getaddrinfo(name, None, socket.AF_INET6)[0][4][0]


socket.gethostbyname = gethostbyname

from halo.weight_sync.transport import rendezvous  # noqa: E402

socket6 = types.ModuleType("socket_ipv6")
socket6.__dict__.update(socket.__dict__)
socket6.AF_INET = socket.AF_INET6
rendezvous.socket = socket6

script, sys.argv = sys.argv[1], sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
print(f"[ipv6_halo] gethostbyname and halo.weight_sync.transport.rendezvous patched for IPv6; running {script}",
      flush=True)
runpy.run_path(script, run_name="__main__")
