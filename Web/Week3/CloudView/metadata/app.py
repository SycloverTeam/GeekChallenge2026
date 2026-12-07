import json
from flask import Flask, jsonify, request

app = Flask(__name__)

# 用户数据由 web 容器写入（注册时生成凭证），两者共享 /data volume
USERS_FILE = "/data/users.json"
ROLE = "oss-flag-role"


def load_users():
    try:
        with open(USERS_FILE) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (IOError, ValueError):
        return {}


@app.route("/latest/meta-data/")
def meta_root():
    return (
        "dns-conf/\n"
        "eipv4\n"
        "hostname\n"
        "image-id\n"
        "instance-id\n"
        "mac\n"
        "network-type\n"
        "ntp-conf/\n"
        "owner-account-id\n"
        "private-ipv4\n"
        "ram/\n"
        "region-id\n"
        "serial-number\n"
        "source-address\n"
        "vpc-cidr-block\n"
        "vpc-id\n"
        "zone-id\n"
        "instance/\n"
    )


@app.route("/latest/meta-data/hostname")
def hostname():
    return "iZctf-ssrf-aliyun-001\n"


@app.route("/latest/meta-data/instance-id")
def instance_id():
    return "i-ctf-ssrf-aliyun-001\n"


@app.route("/latest/meta-data/image-id")
def image_id():
    return "aliyun_3_x64_20G_alibase_20250101.vhd\n"


@app.route("/latest/meta-data/mac")
def mac():
    return "00:16:3e:aa:bb:cc\n"


@app.route("/latest/meta-data/network-type")
def network_type():
    return "vpc\n"


@app.route("/latest/meta-data/private-ipv4")
def private_ipv4():
    return "172.20.0.2\n"


@app.route("/latest/meta-data/eipv4")
def eipv4():
    return "123.57.12.34\n"


@app.route("/latest/meta-data/region-id")
def region_id():
    return "cn-hangzhou\n"


@app.route("/latest/meta-data/zone-id")
def zone_id():
    return "cn-hangzhou-g\n"


@app.route("/latest/meta-data/owner-account-id")
def owner_account_id():
    return "1234567890123456\n"


@app.route("/latest/meta-data/serial-number")
def serial_number():
    return "ctf-serial-001\n"


@app.route("/latest/meta-data/source-address")
def source_address():
    return "172.20.0.2\n"


@app.route("/latest/meta-data/vpc-id")
def vpc_id():
    return "vpc-ctf-001\n"


@app.route("/latest/meta-data/vpc-cidr-block")
def vpc_cidr():
    return "172.20.0.0/16\n"


@app.route("/latest/meta-data/dns-conf/nameservers")
def dns_nameservers():
    return "100.100.2.136\n100.100.2.138\n"


@app.route("/latest/meta-data/ntp-conf/ntp-servers")
def ntp_servers():
    return "ntp.aliyun.com\n"


@app.route("/latest/meta-data/instance/virtual-name")
def virtual_name():
    return "iZctf-ssrf-aliyun-001\n"


@app.route("/latest/meta-data/ram/security-credentials/")
def list_roles():
    return ROLE + "\n"


@app.route("/latest/meta-data/ram/security-credentials/<role>")
def get_creds(role):
    if role != ROLE:
        return "NoSuchRole", 404
    # 凭证按发起请求的用户返回（web 容器 SSRF 转发时注入 X-User）
    username = request.headers.get("X-User", "")
    users = load_users()
    if username not in users:
        return "NoCredentialsForUser", 404
    u = users[username]
    return jsonify(
        AccessKeyId=u.get("ak", ""),
        AccessKeySecret=u.get("sk", ""),
        SecurityToken=u.get("token", ""),
        Code="Success",
        Expiration="2030-12-31T23:59:59Z",
        LastUpdated="2024-01-01T00:00:00Z",
    )


@app.route("/latest/user-data")
def user_data():
    return "#!/bin/sh\necho 'CloudView bootstrap'\n"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=1338)
