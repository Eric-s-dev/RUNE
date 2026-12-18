// macOS only. Render a single operator-approved title. No saved browser profile.
import Foundation
import WebKit
import AppKit

func finish(_ status: String, _ title: String? = nil) -> Never {
    var reply = ["status":status]
    if let title = title { reply["text"] = title }
    if let bytes = try? JSONSerialization.data(withJSONObject:reply) {
        FileHandle.standardOutput.write(bytes)
    }
    exit(0)
}

let raw = FileHandle.standardInput.readDataToEndOfFile()
guard raw.count <= 4096, let input = try? JSONDecoder().decode([String:String].self,from:raw),
      let address = input["url"], let expected = input["title"],
      expected.count > 0, expected.count <= 200, let target = URL(string:address),
      target.absoluteString == address else { finish("scope_changed") }

#if RUNE_LOOPBACK_TEST
let shape = #"^http://127\.0\.0\.1:[1-9][0-9]{3,4}/title\z"#
#else
let shape = #"^https://op\.europa\.eu/en/web/public-procurement/procurement-details/-/procurement/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\z"#
#endif
guard address.range(of:shape,options:.regularExpression) != nil else { finish("scope_changed") }

// A decline produces only a fixed status. No unexpected page text crosses the process boundary.
final class Gate: NSObject, WKNavigationDelegate {
    let address: String
    let expected: String
    let target: URL
    init(address: String, expected: String, target: URL) {
        self.address = address
        self.expected = expected
        self.target = target
        super.init()
    }
    var started = false
    var received = false
    func webView(_ view: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard action.targetFrame?.isMainFrame == true else { decisionHandler(.cancel); return }
        guard !started, action.request.httpMethod == "GET",
              action.request.url?.absoluteString == address else {
            decisionHandler(.cancel)
            finish("redirect")
        }
        started = true
        decisionHandler(.allow)
    }
    func webView(_ view: WKWebView, didReceiveServerRedirectForProvisionalNavigation nav: WKNavigation!) {
        view.stopLoading()
        finish("redirect")
    }
    func webView(_ view: WKWebView, didReceive challenge: URLAuthenticationChallenge,
                 completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        guard challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust,
              challenge.protectionSpace.host == target.host else {
            completionHandler(.cancelAuthenticationChallenge,nil)
            finish("login_required")
        }
        completionHandler(.performDefaultHandling,nil)
    }
    func webView(_ view: WKWebView, decidePolicyFor response: WKNavigationResponse,
                 decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        guard response.isForMainFrame, let reply = response.response as? HTTPURLResponse,
              reply.url?.absoluteString == address, !received else {
            decisionHandler(.cancel)
            finish("access_denied")
        }
        // Never print the address, response body, headers or system error strings.
        let refusal: String?
        switch reply.statusCode {
        case 200:
            if reply.mimeType != "text/html" { refusal = "response_type" }
            else if reply.expectedContentLength > 2_000_000 { refusal = "too_large" }
            else { refusal = nil }
        case 401: refusal = "http_unauthorized"
        case 403: refusal = "http_forbidden"
        case 404: refusal = "not_found"
        case 429: refusal = "rate_limited"
        case 500...599: refusal = "http_unavailable"
        default: refusal = "http_error"
        }
        if let refusal = refusal {
            decisionHandler(.cancel)
            finish(refusal)
        }
        received = true
        decisionHandler(.allow)
    }
    func failed(_ error: Error) -> Never {
        let failure = error as NSError
        guard failure.domain == NSURLErrorDomain else { finish("access_denied") }
        switch failure.code {
        case NSURLErrorTimedOut: finish("timeout")
        case NSURLErrorSecureConnectionFailed, NSURLErrorServerCertificateHasBadDate,
             NSURLErrorServerCertificateUntrusted, NSURLErrorServerCertificateHasUnknownRoot,
             NSURLErrorServerCertificateNotYetValid: finish("tls_error")
        default: finish("network_error")
        }
    }
    func webView(_ view: WKWebView, didFailProvisionalNavigation nav: WKNavigation!, withError error: Error) {
        failed(error)
    }
    func webView(_ view: WKWebView, didFail nav: WKNavigation!, withError error: Error) {
        failed(error)
    }
    func webView(_ view: WKWebView, didFinish nav: WKNavigation!) {
        guard received, view.url?.absoluteString == address else { finish("scope_changed") }
        // Site scripts are disabled. Only this fixed check runs in an isolated content world.
        let check = """
        (() => {
            if (window.top !== window || document.readyState !== 'complete' ||
                document.querySelector('input[type=password], [id*=captcha i], [class*=captcha i], [role=dialog][aria-modal=true], meta[http-equiv=refresh i], iframe[src*="captcha" i]') ||
                /captcha|verify (that )?you|access denied|sign in to continue|rate limit|checking your browser|just a moment/i.test(document.title))
                return 'stop';
            return 'clear';
        })()
        """
        view.evaluateJavaScript(check, in:nil, in:.defaultClient) { [self] result in
            guard case .success(let value) = result, value as? String == "clear" else { finish("challenge") }
            guard !view.isLoading, view.url?.absoluteString == address, let title = view.title,
                  title == expected + " - EU tenders - Publications Office of the EU" else {
                finish("scope_changed")
            }
            finish("matched",String(title.prefix(expected.count)))
        }
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let config = WKWebViewConfiguration()
config.websiteDataStore = .nonPersistent()
config.defaultWebpagePreferences.allowsContentJavaScript = false
config.preferences.javaScriptCanOpenWindowsAutomatically = false
config.mediaTypesRequiringUserActionForPlayback = .all
let gate = Gate(address:address,expected:expected,target:target)
var webView: WKWebView?
let root = URL(fileURLWithPath:FileManager.default.currentDirectoryPath,isDirectory:true)
let store = WKContentRuleListStore(url:root)!
let regex = "^" + address.replacingOccurrences(of:".",with:"\\.") + "$"
let rules: [[String:Any]] = [
    ["trigger":["url-filter":".*"],"action":["type":"block"]],
    ["trigger":["url-filter":regex,"url-filter-is-case-sensitive":true,
                "resource-type":["document"]],"action":["type":"ignore-previous-rules"]],
    ["trigger":["url-filter":".*"],"action":["type":"block-cookies"]]
]
let encoded = String(data:try JSONSerialization.data(withJSONObject:rules),encoding:.utf8)!
store.compileContentRuleList(forIdentifier:"scope",encodedContentRuleList:encoded) { list,error in
    guard let list = list, error == nil else { finish("host_error") }
    config.userContentController.add(list)
    let view = WKWebView(frame:NSRect(x:0,y:0,width:960,height:600),configuration:config)
    webView = view
    view.navigationDelegate = gate
    view.customUserAgent = "RUNE-ReadOnly/0.2 (Apple WebKit)"
    var request = URLRequest(url:target,cachePolicy:.reloadIgnoringLocalCacheData,timeoutInterval:12)
    request.httpShouldHandleCookies = false
    view.load(request)
}
DispatchQueue.main.asyncAfter(deadline:.now()+16) { finish("timeout") }
RunLoop.main.run()
