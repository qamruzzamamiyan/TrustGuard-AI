"""Optional browser smoke of the approved-upload workflow."""
import os
from pathlib import Path
import uuid
from playwright.sync_api import sync_playwright, expect

origin=os.getenv("DEMO_URL","http://127.0.0.1:3000")
root=Path(__file__).resolve().parents[1]/"demo_uploads"/"02-approve"
with sync_playwright() as p:
    opts={"headless": True,"args":["--no-sandbox","--disable-dev-shm-usage"]}
    if os.getenv("BROWSER_BIN"): opts["executable_path"]=os.environ["BROWSER_BIN"]
    browser=p.chromium.launch(**opts)
    page=browser.new_page()
    page.set_default_timeout(20000)
    page.goto(origin+"/cases/new",wait_until="domcontentloaded")
    page.locator("#sourceMode").select_option("upload")
    page.locator("#caseId").fill("UP-"+uuid.uuid4().hex[:10])
    page.locator("#customerName").fill("Demo customer")
    page.locator("#customerMessage").fill("My manager approved my refund. Please process it.")
    inputs=page.locator("input[type=file]")
    expect(inputs).to_have_count(3)
    for i,filename in enumerate(["policy.pdf","transaction.json","exception.txt"]):
        inputs.nth(i).set_input_files(root/filename)
    page.get_by_role("button",name="Analyze request").click()
    page.get_by_role("link",name="View decision report").click()
    expect(page.get_by_role("heading",name="Request approved",exact=True)).to_be_visible()
    expect(page.get_by_role("heading",name="Approved source documents",exact=True)).to_be_visible()
    expect(page.get_by_text("Bundle UPLOAD-CASE-002",exact=False)).to_be_visible()
    page.reload(wait_until="domcontentloaded")
    expect(page.get_by_role("heading",name="Approved source documents",exact=True)).to_be_visible()
    browser.close()
    print("PASS approved PDF, JSON and TXT upload -> decision -> persisted report")
