import Cocoa
import WebKit

func configure(_ task:Process,_ folder:URL,_ test:Bool) throws {
            let path="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
            guard let python=path.split(separator:":").map({String($0)+"/python3"}).first(where:{FileManager.default.isExecutableFile(atPath:$0)}) else { throw NSError(domain:"Przystan",code:1,userInfo:[NSLocalizedDescriptionKey:"Brak Pythona 3.9 lub nowszego."]) }
            task.executableURL=URL(fileURLWithPath:python)
            task.currentDirectoryURL=folder
            var env=ProcessInfo.processInfo.environment
            env["PATH"]=path
            if test { env["HOME"]=NSTemporaryDirectory()+UUID().uuidString }
            task.environment=env
            task.arguments=["-E","-s","-B","-u","panel.py","--native"]
}

func checkBridge() throws {
    let task=Process(), input=Pipe(), output=Pipe()
    try configure(task,Bundle.main.resourceURL!,true)
    task.standardInput=input;task.standardOutput=output
    try task.run()
    try input.fileHandleForWriting.write(contentsOf:Data("{}\n".utf8))
    try input.fileHandleForWriting.close()
    let bytes=output.fileHandleForReading.readDataToEndOfFile()
    task.waitUntilExit()
    let json=try JSONSerialization.jsonObject(with:bytes) as? [String:Any]
    guard task.terminationStatus==0, let worlds=json?["worlds"] as? [[String:Any]], worlds.isEmpty, json?["repo"] as? String=="" else {exit(1)}
    print("OK: Swift → Python → konfiguracja")
}

final class Panel: NSObject, NSApplicationDelegate, NSWindowDelegate, WKUIDelegate, WKNavigationDelegate, WKScriptMessageHandlerWithReply {
    let window = NSWindow(contentRect: NSRect(x:0,y:0,width:810,height:555),styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
    let task = Process(), input = Pipe(), output = Pipe(), errors = Pipe()
    let test = CommandLine.arguments.contains("--smoke")
    var web: WKWebView!
    var stopped=false, loaded=false, busy=false
    var reply: ((Any?, String?) -> Void)?
    var buffer=Data(), diagnostic=""
    func applicationDidFinishLaunching(_ note: Notification) {
        window.title="Przystań • Valheim"
        window.delegate=self
        window.minSize=NSSize(width:620,height:450)
        window.isReleasedWhenClosed=false
        window.center()
        let config=WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.userContentController.addScriptMessageHandler(self,contentWorld:.page,name:"syncPanel")
        web=WKWebView(frame:window.contentView!.bounds,configuration:config)
        web.uiDelegate=self
        web.navigationDelegate=self
        window.contentView=web
        if !test { window.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps:true) }
        do {
            let folder=Bundle.main.resourceURL!
            func resource(_ filename:String) throws -> String {
                try String(contentsOf:folder.appendingPathComponent(filename), encoding:.utf8)
            }
            let html=try resource("panel.html")
                .replacingOccurrences(of:"/* css */", with:resource("panel.css"))
                .replacingOccurrences(of:"/* js */", with:resource("panel.js"))
            try configure(task, folder, test)
            task.standardInput=input; task.standardOutput=output; task.standardError=errors
            errors.fileHandleForReading.readabilityHandler={ h in
                let chunk=h.availableData
                if chunk.isEmpty { h.readabilityHandler=nil;return }
                DispatchQueue.main.async { self.diagnostic=String((self.diagnostic+String(decoding:chunk,as:UTF8.self)).suffix(1200)) }
            }
            output.fileHandleForReading.readabilityHandler={ h in
                let chunk=h.availableData
                if chunk.isEmpty { h.readabilityHandler=nil;return }
                DispatchQueue.main.async { self.receive(chunk) }
            }
            task.terminationHandler={ _ in DispatchQueue.main.asyncAfter(deadline:.now()+0.15){ self.fail("Moduł synchronizacji zakończył pracę. "+self.diagnostic) } }
            try task.run()
            web.loadHTMLString(html,baseURL:nil)
            DispatchQueue.main.asyncAfter(deadline:.now()+20){ if !self.loaded {self.fail("Panel nie odpowiedział w ciągu 20 sekund. "+self.diagnostic)} }
        } catch {fail(error.localizedDescription)}
    }
    func receive(_ bytes:Data){
        buffer.append(bytes)
        guard let idx=buffer.firstIndex(of:10) else{return}
        let line=Data(buffer[..<idx])
        buffer.removeSubrange(...idx)
        guard let obj=try? JSONSerialization.jsonObject(with:line) as? [String:Any] else{fail("Błąd odpowiedzi modułu synchronizacji.");return}
        busy=obj["busy"] as? Bool ?? false
        let cb=reply; reply=nil
        cb?(obj,nil)
        if !loaded {
            loaded=true
            if test {
                DispatchQueue.main.asyncAfter(deadline:.now()+0.4){
                    self.web.evaluateJavaScript("document.getElementById('setupTitle').textContent"){ v,e in
                        guard let label=v as? String,label.contains("Repozytorium") else {self.fail("Brak interfejsu");return}
                        print("OK: "+label);self.stop();exit(0)
                    }
                }
            }
        }
    }
    func userContentController(_ controller:WKUserContentController,didReceive message:WKScriptMessage,replyHandler:@escaping (Any?,String?)->Void){
        guard message.frameInfo.isMainFrame,reply==nil,!stopped,task.isRunning,let body=message.body as? [String:Any],var data=try? JSONSerialization.data(withJSONObject:body) else {replyHandler(nil,"Panel niedostępny");return}
        data.append(10)
        reply=replyHandler
        do { try input.fileHandleForWriting.write(contentsOf:data) } catch { fail(error.localizedDescription) }
    }
    func stop(){
        stopped=true
        reply?(nil,"Zamknięto"); reply=nil
        try? input.fileHandleForWriting.close()
    }
    func fail(_ msg:String){
        if stopped{return}
        stop()
        if test { print(msg);exit(1) }
        let a=NSAlert();a.messageText="Nie udało się otworzyć panelu";a.informativeText=msg;a.runModal()
        NSApp.terminate(nil)
    }
    func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows flag:Bool)->Bool{
        window.makeKeyAndOrderFront(nil);return true
    }
    func windowShouldClose(_ sender:NSWindow)->Bool {
        if busy || reply != nil {sender.miniaturize(nil);return false}
        return true
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool {true}
    func applicationShouldTerminate(_ sender:NSApplication)->NSApplication.TerminateReply {
        if !stopped && (busy || reply != nil) {window.makeKeyAndOrderFront(nil);NSSound.beep();return .terminateCancel}
        stop();return .terminateNow
    }
    func webViewWebContentProcessDidTerminate(_ webView:WKWebView){ webView.reload() }
    func webView(_ webView:WKWebView,runJavaScriptAlertPanelWithMessage message:String,initiatedByFrame frame:WKFrameInfo,completionHandler:@escaping ()->Void){
        let a=NSAlert();a.messageText=message;a.runModal();completionHandler()
    }
    func webView(_ webView:WKWebView,runJavaScriptConfirmPanelWithMessage message:String,initiatedByFrame frame:WKFrameInfo,completionHandler:@escaping (Bool)->Void){
        let a=NSAlert();a.messageText=message;a.addButton(withTitle:"Kontynuuj");a.addButton(withTitle:"Anuluj");completionHandler(a.runModal() == .alertFirstButtonReturn)
    }
    func webView(_ webView:WKWebView,runJavaScriptTextInputPanelWithPrompt prompt:String,defaultText:String?,initiatedByFrame frame:WKFrameInfo,completionHandler:@escaping (String?)->Void){
        let a=NSAlert();a.messageText=prompt
        let field=NSTextField(frame:NSRect(x:0,y:0,width:260,height:26));a.accessoryView=field
        a.addButton(withTitle:"Potwierdź");a.addButton(withTitle:"Anuluj");a.window.initialFirstResponder=field
        completionHandler(a.runModal() == .alertFirstButtonReturn ? field.stringValue:nil)
    }
}
signal(SIGPIPE,SIG_IGN)
if CommandLine.arguments.contains("--check") { try checkBridge(); exit(0) }
let app=NSApplication.shared
let panel=Panel()
app.delegate=panel
app.setActivationPolicy(panel.test ? .accessory : .regular)
let menu=NSMenu(), item=NSMenuItem(), sub=NSMenu()
menu.addItem(item);item.submenu=sub
sub.addItem(withTitle:"Zamknij Przystań",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
let editItem=NSMenuItem(),edit=NSMenu(title:"Edycja")
menu.addItem(editItem);editItem.submenu=edit
for (label,action,key) in [("Wytnij","cut:","x"),("Kopiuj","copy:","c"),("Wklej","paste:","v"),("Zaznacz wszystko","selectAll:","a")] {
    edit.addItem(withTitle:label,action:NSSelectorFromString(action),keyEquivalent:key)
}
app.mainMenu=menu
app.run()
