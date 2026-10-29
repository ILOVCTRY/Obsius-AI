const API = "http://127.0.0.1:8420"
const ARTICLE_URL = /^https:\/\/zhuanlan\.zhihu\.com\/p\/\d+\/?(?:[?#].*)?$/
const POLL_ALARM = "reader-task-poll"
let activeTask = false

async function setBadge(tabId, text, color, title) {
  if (!Number.isInteger(tabId)) return
  await chrome.action.setBadgeText({ tabId, text })
  await chrome.action.setBadgeBackgroundColor({ tabId, color })
  if (title) await chrome.action.setTitle({ tabId, title })
}

async function importTab(tabId, expectedUrl) {
  const [{ result: page }] = await chrome.scripting.executeScript({
    target: { tabId },
    func: () => ({
      url: location.href,
      title: document.title || "",
      ready: document.readyState,
      text: (document.querySelector("article") || document.querySelector("main") || document.body)?.innerText || "",
      html: "<!doctype html>" + document.documentElement.outerHTML,
    }),
  })
  if (!page || !ARTICLE_URL.test(page.url) || new URL(page.url).pathname !== new URL(expectedUrl).pathname) {
    throw new Error("浏览器最终页面与目标知乎文章不一致")
  }
  if (page.ready !== "complete" || page.text.trim().length < 400) {
    throw new Error("知乎文章尚未完成渲染或正文不足 400 字")
  }
  if (new Blob([page.html]).size > 12 * 1024 * 1024) throw new Error("文章页面超过 12 MiB")
  const response = await fetch(`${API}/api/intel/read/import-browser`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ url: expectedUrl, html: page.html }),
  })
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(payload.detail || `本机阅读器返回 HTTP ${response.status}`)
  return payload
}

async function processTask(task) {
  activeTask = true
  let tabId = null
  try {
    const tab = await chrome.tabs.create({ url: task.url, active: true })
    tabId = tab.id
    await setBadge(tabId, "...", "#2563eb", "正在通过当前 Chrome 会话读取知乎文章")
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        chrome.tabs.onUpdated.removeListener(listener)
        reject(new Error("等待知乎文章加载超时（45 秒）"))
      }, 45000)
      const listener = (updatedId, change) => {
        if (updatedId !== tabId || change.status !== "complete") return
        chrome.tabs.onUpdated.removeListener(listener)
        clearTimeout(timer)
        resolve()
      }
      chrome.tabs.onUpdated.addListener(listener)
      chrome.tabs.get(tabId).then((current) => {
        if (current.status === "complete") {
          chrome.tabs.onUpdated.removeListener(listener)
          clearTimeout(timer)
          resolve()
        }
      }).catch(reject)
    })
    await new Promise((resolve) => setTimeout(resolve, 1800))
    await importTab(tabId, task.url)
    await setBadge(tabId, "OK", "#15803d", "文章正文已导入阅读器")
  } catch (error) {
    await setBadge(tabId, "ERR", "#b91c1c", String(error?.message || error))
    await fetch(`${API}/api/intel/read/browser-task/${encodeURIComponent(task.task_id)}/fail`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ error: String(error?.message || error).slice(0, 300) }),
    }).catch(() => {})
  } finally {
    activeTask = false
  }
}

async function pollTasks() {
  if (activeTask) return
  try {
    const response = await fetch(`${API}/api/intel/read/browser-task/next`)
    if (!response.ok) return
    const task = await response.json()
    if (task.task_id && ARTICLE_URL.test(task.url || "")) await processTask(task)
  } catch (_) {}
}

chrome.alarms.create(POLL_ALARM, { periodInMinutes: 0.5 })
chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === POLL_ALARM) void pollTasks()
})
void pollTasks()

chrome.action.onClicked.addListener(async (tab) => {
  const tabId = tab.id
  const url = tab.url || ""
  if (!Number.isInteger(tabId) || !ARTICLE_URL.test(url)) {
    await setBadge(tabId, "URL", "#b45309", "请在知乎专栏文章页使用导入")
    return
  }
  try {
    await importTab(tabId, url)
    await setBadge(tabId, "OK", "#15803d", "文章已导入本机阅读器")
  } catch (error) {
    await setBadge(tabId, "ERR", "#b91c1c", String(error?.message || error))
  }
})
