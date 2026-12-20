"""AASAN Windows/macOS/Linux deployment helper. Python standard library only."""
import argparse
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import urllib.request
import urllib.error
import zipfile

ROOT = Path(__file__).resolve().parent


def command(name, *args, capture=False, directory=ROOT, overrides=None):
    exe = shutil.which(name)
    if not exe:
        raise SystemExit(f"Install {name} and reopen your terminal.")
    env = dict(os.environ, AWS_PAGER="")
    env.update(overrides or {})
    result = subprocess.run([exe, *args], cwd=directory, env=env, check=True, text=True,
                            encoding="utf-8", stdout=subprocess.PIPE if capture else None)
    return result.stdout


def aws(*args):
    data = command("aws", *args, "--profile", config.profile, "--region", config.region, "--output", "json", capture=True)
    return json.loads(data) if data else {}


def outputs():
    result = aws("cloudformation", "describe-stacks", "--stack-name", config.stack)
    stack = result["Stacks"][0]
    if stack["StackStatus"] not in ("CREATE_COMPLETE", "UPDATE_COMPLETE", "UPDATE_ROLLBACK_COMPLETE"):
        raise SystemExit("Stack is not ready: " + stack["StackStatus"])
    return {x["OutputKey"]: x["OutputValue"] for x in stack["Outputs"]}


def check():
    command("sam", "--version")
    command("node", "--version")
    if command("docker", "info", "--format", "{{.OSType}}", capture=True).strip() != "linux":
        raise SystemExit("Start Docker Desktop in Linux container mode.")
    identity = aws("sts", "get-caller-identity")
    print(f"Authenticated profile {config.profile}, account ending {identity['Account'][-4:]}, {config.region}.")
    command("sam","validate","--lint","--region",config.region,"--profile",config.profile)
    print("Checks passed. The availability of each AWS service and your deployment permissions still need verification.")


def deploy():
    check()
    command("sam","build","--template-file","template.yaml","--profile",config.profile,"--region",config.region)
    print("SAM will upload build artifacts before the stack confirmation. Review the change set.")
    command("sam","deploy","--template-file",".aws-sam/build/template.yaml",
            "--stack-name",config.stack,"--region",config.region,"--profile",config.profile,
            "--capabilities","CAPABILITY_IAM","--resolve-s3","--resolve-image-repos",
            "--confirm-changeset","--no-fail-on-empty-changeset")
    print("Infrastructure ready. Run python aws_demo.py publish next.")


def frontend_zip(settings):
    frontend = ROOT / "frontend"
    command("npm","ci","--no-audit","--no-fund",directory=frontend)
    command("npm","run","build",directory=frontend,overrides={
        "VITE_API_URL":settings["ApiUrl"], "VITE_COGNITO_CLIENT_ID":settings["ClientId"],
        "VITE_COGNITO_REGION":config.region})
    dist = frontend / "dist"
    if not (dist / "index.html").is_file():
        raise SystemExit("Missing dist/index.html")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer,"w",zipfile.ZIP_DEFLATED) as archive:
        for asset in dist.rglob("*"):
            if asset.is_file():
                archive.write(asset,asset.relative_to(dist).as_posix())
    return buffer.getvalue()


def publish():
    settings = outputs()
    data = frontend_zip(settings)
    branch = ["--app-id",settings["AppId"],"--branch-name","main"]
    deployment = aws("amplify","create-deployment",*branch)
    req = urllib.request.Request(deployment["zipUploadUrl"],data=data,method="PUT",
                                 headers={"Content-Type":"application/zip"})
    try:
        with urllib.request.urlopen(req,timeout=120) as upload:
            print("Upload HTTP",upload.status)
    except urllib.error.URLError as exc:
        raise SystemExit(f"Amplify upload failed (HTTP {getattr(exc,'code','unavailable')}). Retry publish.") from None
    job = [*branch,"--job-id",deployment["jobId"]]
    aws("amplify","start-deployment",*job)
    for _ in range(90):
        status = aws("amplify","get-job",*job)["job"]["summary"]["status"]
        if status == "SUCCEED":
            print("Open", settings["StudioUrl"])
            return
        if status in ("FAILED","CANCELLED"):
            raise SystemExit(f"Amplify job {status}. Inspect the main branch in Amplify Hosting.")
        time.sleep(5)
    print("Check the Amplify Hosting console for the final deployment status.")


def invite():
    settings = outputs()
    email = input("Email to invite as a new organizer: ").strip()
    if not re.fullmatch(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",email):
        raise SystemExit("Enter a valid email.")
    aws("cognito-idp","admin-create-user","--user-pool-id",settings["UserPoolId"],
        "--username",email,"--user-attributes","Name=email,Value="+email,
        "--desired-delivery-mediums","EMAIL")
    print("Invitation requested. Check your inbox and spam folder. Open",settings["StudioUrl"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["check","deploy","publish","invite","status"])
    parser.add_argument("--region",default="ap-southeast-2")
    parser.add_argument("--profile",default="aasan")
    parser.add_argument("--stack",default="aasan-ai")
    config = parser.parse_args()
    try:
        if config.action == "status":
            settings = outputs()
            print("Studio:",settings["StudioUrl"],"\nAPI:",settings["ApiUrl"],"\nRetained bucket:",settings["Bucket"])
        else:
            {"check":check,"deploy":deploy,"publish":publish,"invite":invite}[config.action]()
    except subprocess.CalledProcessError as err:
        raise SystemExit(f"Stopped at {Path(err.cmd[0]).name} (exit {err.returncode}). See error above.") from None
