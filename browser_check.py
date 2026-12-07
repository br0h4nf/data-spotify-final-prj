"""[FE] Exercise live callbacks and save genuine screenshots of every tab."""
import bootstrap
from bootstrap import ROOT
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

def main():
    dest=ROOT/'deliverables'/'screenshots'; dest.mkdir(parents=True,exist_ok=True)
    errors=[]; checks=[]
    with sync_playwright() as p:
        candidates=[Path('C:/Program Files/Google/Chrome/Application/chrome.exe'),Path.home()/'AppData/Local/Google/Chrome/Application/chrome.exe']
        exe=next((str(x) for x in candidates if x.exists()),None)
        browser=p.chromium.launch(executable_path=exe,headless=True)
        page=browser.new_page(viewport={'width':1600,'height':1150},device_scale_factor=1)
        page.on('pageerror',lambda e: errors.append(str(e)))
        base_url=os.environ.get('DASHBOARD_URL','http://127.0.0.1:8050')
        page.goto(base_url,wait_until='networkidle',timeout=90000)
        page.locator('#main-graph .js-plotly-plot').wait_for(timeout=60000)
        page.wait_for_function("document.querySelector('#record-count').innerText.includes('filtered records')")
        initial=page.locator('#record-count').inner_text()
        page.locator('#feature').select_option('tempo')
        page.wait_for_function("document.querySelector('#observation').innerText.startsWith('tempo:')")
        checks.append('feature callback')
        # Slider changes the filtered population using keyboard navigation.
        handle=page.locator('#popularity').get_by_role('slider',name='Minimum')
        handle.focus(); handle.press('ArrowRight'); handle.press('ArrowRight')
        page.wait_for_function('(initial)=>document.querySelector("#record-count").innerText!==initial',arg=initial)
        checks.append('range slider callback')
        page.get_by_role('button',name='Reset filters').click()
        page.wait_for_function('(initial)=>document.querySelector("#record-count").innerText===initial',arg=initial)
        page.locator('#feature').select_option('energy')
        tabs=[('explore','Explore'),('data','Data & bias'),('statistics','Statistics'),('inference','Inference'),('regression','Regression'),('classification','Classification'),('structure','PCA & outliers'),('clusters','Clusters')]
        from app import VIEWS
        for key,label in tabs:
            page.get_by_role('tab',name=label,exact=True).click()
            page.wait_for_function('(title)=>document.querySelector("#view-title").innerText===title',arg=VIEWS[key][0])
            page.wait_for_timeout(500)
            page.screenshot(path=str(dest/f'{key}.png'),full_page=True)
            for view in VIEWS[key][1:]:
                page.locator('#view').select_option(view)
                page.wait_for_function('(title)=>document.querySelector("#view-title").innerText===title',arg=view,timeout=60000)
                checks.append(view)
        page.locator('#view').select_option('Cluster profiles')
        page.locator('#feature').select_option('popularity')
        page.wait_for_function("document.querySelector('#observation').innerText.includes('mean popularity')")
        page.locator('#cluster-method').select_option('gmm')
        page.wait_for_function("document.querySelector('#result-table').innerText.includes('popularity')")
        checks.append('popularity profile for both cluster methods')
        with page.expect_download() as dl:
            page.get_by_role('button',name='Download CSV').click()
        dl.value.save_as(str(dest/'download-check.csv'))
        assert (dest/'download-check.csv').stat().st_size>10
        checks.append('CSV download')
        page.set_viewport_size({'width':390,'height':844})
        page.get_by_role('tab',name='Explore',exact=True).click()
        page.wait_for_function("document.querySelector('#view-title').innerText==='Distribution'")
        page.screenshot(path=str(dest/'mobile.png'),full_page=True)
        browser.close()
    assert not errors,errors
    (ROOT/'results'/'browser_verification.json').write_text(json.dumps({'url':base_url,'checks':checks,'javascript_errors':errors,'screenshots':8,'mobile_screenshot':True},indent=2),encoding='utf-8')
    print('Browser checks passed:',len(checks),'interactions; eight tabs captured.')

if __name__=='__main__': main()
