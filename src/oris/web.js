// The site's navigation, kept here so every page shows the same links.
(() => {
  // A login that expires while a page is open answers 401 to the page's next
  // request; send the person to log in rather than showing a broken page.
  const fetchOnce = window.fetch.bind(window);
  window.fetch = async (...request) => {
    const response = await fetchOnce(...request);
    if (response.status === 401) location.assign("/login");
    return response;
  };

  const PAGES = [
    ["Chat", "/"],
    ["Tools", "/tools"],
    ["Search", "/search"],
    ["Runs", "/runs"],
    ["Troubleshooting", "/troubleshooting"],
    ["Schedules", "/schedules"],
    ["Settings", "/settings"],
    ["Prompts", "/prompts"],
  ];
  const path = location.pathname;
  const inChat = path.startsWith("/chat/");
  const current = inChat ? "/" : `/${path.split("/")[1]}`;

  // Remembered per tab, because a conversation has no other way to be found
  // again once you have moved to another page.
  if (inChat) sessionStorage.setItem("oris-chat", path);

  const nav = document.querySelector("nav");
  for (const [label, href] of PAGES) {
    if (href === current) {
      const here = document.createElement("span");
      here.textContent = label;
      here.setAttribute("aria-current", "page");
      nav.append(here);
      continue;
    }
    const link = document.createElement("a");
    link.textContent = label;
    link.target = "_self";
    link.href = href === "/" ? sessionStorage.getItem("oris-chat") ?? "/" : href;
    nav.append(link);
  }

  const logOut = document.createElement("button");
  logOut.textContent = "Log out";
  logOut.className = "log-out";
  logOut.addEventListener("click", async () => {
    await fetchOnce("/api/logout", { method: "POST" });
    location.assign("/login");
  });
  nav.append(logOut);
})();
