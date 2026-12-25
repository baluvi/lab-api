import ssl, sys, urllib.request, urllib.error
d = "/var/run/secrets/kubernetes.io/serviceaccount/"
req = urllib.request.Request("https://kubernetes.default.svc" + sys.argv[1],
    headers={"Authorization": "Bearer " + open(d + "token").read()})
try:
    r = urllib.request.urlopen(req, context=ssl.create_default_context(cafile=d + "ca.crt"), timeout=5)
    print(r.status, "OK")
except urllib.error.HTTPError as e:
    print(e.code, e.reason)
