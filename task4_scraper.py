#!/usr/bin/env python3
"""
scrape_demo_no_installs.py

No-dependency scraper UI that scrapes products from:
    http://books.toscrape.com/

Uses only Python standard library:
 - urllib.request to fetch pages
 - html.parser.HTMLParser to parse HTML
 - tkinter for simple GUI
 - csv to save results

Extracts: Product title, Price, Rating (text), Link.
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from html.parser import HTMLParser
from urllib.request import urlopen, Request
from urllib.parse import urljoin
import csv
import time

BASE = "http://books.toscrape.com/"

# ------------------------------
# Simple HTML parser for the demo site
# ------------------------------
class BooksParser(HTMLParser):
    def __init__(self, base_url):
        super().__init__()
        self.base = base_url
        self.in_article = False
        self.in_h3 = False
        self.in_price = False
        self.current = {}
        self.results = []
        self._buffer = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "article" and attrs.get("class", "").find("product_pod") != -1:
            self.in_article = True
            self.current = {"title": "", "price": "", "rating": "", "link": ""}
        if not self.in_article:
            return

        # title + link are inside <h3><a title="..."></a></h3>
        if tag == "h3":
            self.in_h3 = True
        if self.in_h3 and tag == "a":
            # title often in 'title' attribute; href is relative link
            title = attrs.get("title")
            href = attrs.get("href", "")
            if title:
                self.current["title"] = title.strip()
            if href:
                self.current["link"] = urljoin(self.base, href.strip())

        # price
        if tag == "p" and attrs.get("class", "").find("price_color") != -1:
            self.in_price = True
            self._buffer = ""

        # rating is encoded in class like <p class="star-rating Three">
        if tag == "p" and attrs.get("class", "").find("star-rating") != -1:
            # class e.g. "star-rating Three"
            cls = attrs.get("class", "")
            parts = cls.split()
            if len(parts) >= 2:
                self.current["rating"] = parts[-1]

    def handle_endtag(self, tag):
        if tag == "article" and self.in_article:
            # finished one product
            self.in_article = False
            # finalize current
            # ensure link uses base if missing
            if self.current:
                self.current["title"] = self.current.get("title", "").strip()
                self.current["price"] = self.current.get("price", "").strip()
                self.current["rating"] = self.current.get("rating", "").strip()
                self.current["link"] = self.current.get("link", "")
                self.results.append(self.current)
            self.current = {}
        if tag == "h3":
            self.in_h3 = False
        if tag == "p" and self.in_price:
            self.in_price = False
            # buffer contains price text like "£51.77"
            self.current["price"] = self._buffer.strip()
            self._buffer = ""

    def handle_data(self, data):
        if self.in_price:
            self._buffer += data

# ------------------------------
# Fetch helper
# ------------------------------
def fetch_url(url, timeout=10):
    """
    Fetches URL and returns text.
    Uses a browser-like User-Agent so server treats it kindly.
    """
    req = Request(url, headers={
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/100.0 Safari/537.36"
    })
    with urlopen(req, timeout=timeout) as resp:
        charset = resp.headers.get_content_charset() or "utf-8"
        return resp.read().decode(charset, errors="replace")

# ------------------------------
# Scraper logic for demo site
# ------------------------------
def scrape_books_pages(pages=1, progress_callback=None, delay=0.6):
    """
    Scrape first `pages` pages from books.toscrape.com
    Returns list of [title, price, rating, link]
    """
    results = []
    for p in range(1, pages+1):
        if p == 1:
            url = BASE
        else:
            url = urljoin(BASE, f"catalogue/page-{p}.html")

        if progress_callback:
            progress_callback(f"Fetching page {p} ...")
        try:
            html = fetch_url(url)
        except Exception as e:
            if progress_callback:
                progress_callback(f"Failed to fetch page {p}: {e}")
            break

        parser = BooksParser(BASE)
        parser.feed(html)
        for item in parser.results:
            results.append([item.get("title",""), item.get("price",""), item.get("rating",""), item.get("link","")])

        # polite delay
        time.sleep(delay)

    if progress_callback:
        progress_callback(f"Done. Found {len(results)} items.")
    return results

# ------------------------------
# GUI
# ------------------------------
class ScraperGUI:
    def __init__(self, master):
        self.master = master
        master.title("Demo E-commerce Scraper (No installs required)")
        master.geometry("820x640")
        master.resizable(False, False)

        frm = tk.Frame(master, padx=12, pady=10)
        frm.pack(fill="both", expand=True)

        title = tk.Label(frm, text="Demo Scraper — Books to Scrape", font=("Segoe UI", 18, "bold"))
        title.grid(row=0, column=0, columnspan=4, pady=(0,10), sticky="w")

        tk.Label(frm, text="Pages to scrape (1..50):").grid(row=1, column=0, sticky="w")
        self.pages_var = tk.IntVar(value=2)
        tk.Spinbox(frm, from_=1, to=50, textvariable=self.pages_var, width=6).grid(row=1, column=1, sticky="w")

        self.btn = tk.Button(frm, text="Scrape Demo Site", command=self.start_scrape, bg="#2673b8", fg="white")
        self.btn.grid(row=1, column=2, padx=8)

        self.save_btn = tk.Button(frm, text="Save CSV", command=self.save_csv, state="disabled")
        self.save_btn.grid(row=1, column=3, padx=6)

        # progress label
        self.progress = tk.StringVar(value="Ready")
        tk.Label(frm, textvariable=self.progress).grid(row=2, column=0, columnspan=4, sticky="w", pady=(8,6))

        # treeview table
        cols = ("Title","Price","Rating","Link")
        self.tree = ttk.Treeview(frm, columns=cols, show="headings", height=18)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=180 if c!="Link" else 260, anchor="w")
        self.tree.grid(row=3, column=0, columnspan=4, pady=(6,0))

        # scrollbar
        sb = ttk.Scrollbar(frm, orient="vertical", command=self.tree.yview)
        sb.grid(row=3, column=4, sticky="ns", pady=(6,0))
        self.tree.configure(yscrollcommand=sb.set)

        # sample note
        note = tk.Label(frm, text="This demo scrapes http://books.toscrape.com — a practice site. No extra installs needed.",
                        fg="#2d4f57")
        note.grid(row=4, column=0, columnspan=4, pady=(8,0), sticky="w")

        self.results = []

    def start_scrape(self):
        pages = max(1, min(50, int(self.pages_var.get() or 1)))
        self.btn.config(state="disabled")
        self.save_btn.config(state="disabled")
        self.tree.delete(*self.tree.get_children())
        self.progress.set("Starting...")
        self.master.update_idletasks()
        try:
            # run scraping synchronously but UI updates between pages
            items = []
            for p in range(1, pages+1):
                self.progress.set(f"Fetching page {p} ...")
                self.master.update_idletasks()
                if p == 1:
                    url = BASE
                else:
                    url = urljoin(BASE, f"catalogue/page-{p}.html")
                try:
                    html = fetch_url(url)
                except Exception as e:
                    self.progress.set(f"Error fetching page {p}: {e}")
                    break
                parser = BooksParser(BASE)
                parser.feed(html)
                for it in parser.results:
                    row = [it.get("title",""), it.get("price",""), it.get("rating",""), it.get("link","")]
                    items.append(row)
                    # add to treeview progressively
                    self.tree.insert("", tk.END, values=row)
                self.master.update_idletasks()
                time.sleep(0.4)
            self.results = items
            self.progress.set(f"Finished — found {len(items)} items.")
            if items:
                self.save_btn.config(state="normal")
        finally:
            self.btn.config(state="normal")

    def save_csv(self):
        if not self.results:
            messagebox.showinfo("No data", "No results to save.")
            return
        f = filedialog.asksaveasfilename(defaultextension=".csv",
                                         filetypes=[("CSV","*.csv"), ("All files","*.*")],
                                         title="Save products CSV")
        if not f:
            return
        try:
            with open(f, "w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(["Title","Price","Rating","Link"])
                writer.writerows(self.results)
            messagebox.showinfo("Saved", f"Saved {len(self.results)} rows to {f}")
        except Exception as e:
            messagebox.showerror("Error", f"Could not save file: {e}")

# ------------------------------
# Run
# ------------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = ScraperGUI(root)
    root.mainloop()
