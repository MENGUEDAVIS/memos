"""Run from a Memos checkout with Go, web dependencies, web/dist and Playwright Chromium installed."""
import json
from pathlib import Path
import subprocess
import tempfile

root = Path.cwd()
web = root / 'web'
assert (web / 'dist/sw.js').is_file(), 'Run pnpm build in web first'
src = root / 'internal/linkmeta/html_meta.go'
with tempfile.TemporaryDirectory(dir=web, prefix='e2e-local-') as name:
    tmp = Path(name)
    # A Go overlay replaces just the external HTTP transport and target DNS in this binary.
    source = src.read_text().replace('import (', 'import (\n "os"\n "sync/atomic"', 1)
    assert source.count('Transport: transport,') == 1
    source = source.replace('Transport: transport,', 'Transport: offlineTransport{},')
    fixture = r"""
type offlineTransport struct{}
var paidCalls atomic.Int32
func init(){
    lookupIPAddr = func(context.Context,string)([]net.IPAddr,error){
        return []net.IPAddr{{IP: net.ParseIP("192.0.2.10")}},nil
    }
}
func (offlineTransport) RoundTrip(r *http.Request)(*http.Response,error){
    var data, kind string
    switch r.URL.String(){
    case "https://test.example.org/history":
        if r.Method != "GET" || r.Header.Get("Authorization") != "" {return nil,errors.New("unexpected page request")}
        kind="text/html"
        data="<html><head><title>History</title></head><body></body></html>"
    case "https://api.context.dev/v1/web/scrape":
        n:=paidCalls.Add(1)
        if err:=os.WriteFile(os.Getenv("COUNT_FILE"),[]byte{byte(n)},0600);err!=nil{return nil,err}
        body,err:=io.ReadAll(r.Body)
        if err!=nil || r.Method!="POST" || r.Header.Get("Authorization")!="Bearer offline-fixture" ||
            string(body)!=`{"formats":{"markdown":true},"url":"https://test.example.org/history"}` {
            return nil,errors.New("unexpected provider request")
        }
        kind="application/json"
        data=`{"url":"https://test.example.org/history","markdown":{"requested":true,"success":true,"data":"# History\n\nA few steps to date in the WWW project history are as follows:"}}`
    default: return nil, errors.New("no external traffic in this test")
    }
    return &http.Response{StatusCode:200,Header:http.Header{"Content-Type":{kind}},Body:io.NopCloser(strings.NewReader(data)),Request:r},nil
}
"""
    (tmp/'fixture.go').write_text(source + fixture)
    overlay = tmp/'overlay.json'
    overlay.write_text(json.dumps({'Replace':{str(src):str(tmp/'fixture.go')}}))
    subprocess.run(['go','build','-race','-overlay='+str(overlay),'-o',str(tmp/'server'),'./cmd/memos'],check=True)
    (tmp/'data').mkdir()
    (tmp/'count').write_bytes(bytes([0]))
    (tmp/'config.ts').write_text("""
import {defineConfig} from '@playwright/test';
export default defineConfig({
  testDir: __dirname, testMatch: 'flow.spec.ts', timeout: 90000, expect:{timeout:20000},
  outputDir: __dirname+'/results', use:{baseURL:'http://localhost:3095'},
  webServer:[
    {command:'./server --port 3096 --data ./data',cwd:__dirname,url:'http://localhost:3096/healthz',
     env:{MEMOS_CONTEXT_API_KEY:'offline-fixture',MEMOS_CONTEXT_PUBLIC_URLS:'https://test.example.org/history',COUNT_FILE:__dirname+'/count'}},
    {command:'node_modules/.bin/vite preview --port 3095 --strictPort --host 127.0.0.1',cwd:__dirname+'/..',
     url:'http://localhost:3095/sw.js',env:{DEV_PROXY_SERVER:'http://localhost:3096'}}
  ]
});
""")
    (tmp/'flow.spec.ts').write_text("""
import {test,expect} from '@playwright/test';
import {readFileSync} from 'node:fs';
import {signIn,apiHeaders} from '../tests/offline/session';
test('real browser, gateway and SQLite with synthetic external HTTP',async ({page})=>{
 const calls=()=>readFileSync(__dirname+'/count')[0];
 await page.goto('/');
 await signIn(page);
 const headers=await apiHeaders(page);
 const content='Private introduction\\n\\nhttps://test.example.org/history';
 const res=await page.request.post('/api/memos',{headers,data:{content,visibility:'PRIVATE'}});
 expect(res.ok()).toBe(true);
 const {name}=await res.json();
 await page.goto('/'+name);
 const action=page.getByRole('button',{name:/Context.dev/});
 await action.click();
 const dialog=page.getByRole('dialog');
 await expect(dialog).toContainText('https://test.example.org/history');
 await expect(dialog).toContainText('paid credits');
 await dialog.getByRole('button',{name:'Cancel'}).click();
 expect(calls()).toBe(0);
 await action.click();
 await dialog.getByRole('button',{name:'Confirm'}).click();
 await expect(dialog.getByRole('textbox')).toHaveValue('A few steps to date in the WWW project history are as follows:');
 await dialog.getByRole('textbox').fill('Reviewed text');
 await expect(dialog.getByRole('textbox')).toHaveValue('Reviewed text');
 await page.keyboard.press('Escape');
 await expect(dialog).not.toBeVisible();
 expect(calls()).toBe(1);
 expect((await (await page.request.get('/api/'+name,{headers})).json()).content).toBe(content);
});
""")
    subprocess.run(['node_modules/.bin/playwright','test','--config',str(tmp/'config.ts')],cwd=web,check=True)
