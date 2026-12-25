import json, sys, urllib.request
V = "http://vault:8200/v1/"
jwt = open("/var/run/secrets/kubernetes.io/serviceaccount/token").read()
def call(path, data=None, token=None):
    req = urllib.request.Request(V + path, data=json.dumps(data).encode() if data else None,
        headers={"X-Vault-Token": token} if token else {})
    return json.load(urllib.request.urlopen(req, timeout=5))
auth = call("auth/kubernetes/login", {"role": sys.argv[1], "jwt": jwt})["auth"]
print("policies:", auth["policies"], "ttl:", auth["lease_duration"])
print("secret:", call("secret/data/" + sys.argv[2], token=auth["client_token"])["data"]["data"])
