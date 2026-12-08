# Bulk Domain to IP Lookup in Python (IPv4 and IPv6, to CSV)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/bulk-domain-to-ip-lookup-in-python-ipv4-and-ipv6-to-csv-ib8

import socket

host = "python.org"
print(socket.gethostbyname(host))
print(socket.gethostbyname_ex(host))
print(sorted({i[4][0] for i in socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)}))
