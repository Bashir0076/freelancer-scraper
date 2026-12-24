# Scrapy settings for freelancer_scraper_project project
#
# For simplicity, this file contains only settings considered important or
# commonly used. You can find more settings consulting the documentation:
#
#     https://docs.scrapy.org/en/latest/topics/settings.html
#     https://docs.scrapy.org/en/latest/topics/downloader-middleware.html
#     https://docs.scrapy.org/en/latest/topics/spider-middleware.html

BOT_NAME = "freelancer_scraper_project"

SPIDER_MODULES = ["freelancer_scraper_project.spiders"]
NEWSPIDER_MODULE = "freelancer_scraper_project.spiders"

ADDONS = {}


# Crawl responsibly by identifying yourself (and your website) on the user-agent
#USER_AGENT = "freelancer_scraper_project (+http://www.yourdomain.com)"

# Obey robots.txt rules
ROBOTSTXT_OBEY = False

# Concurrency and throttling settings
#CONCURRENT_REQUESTS = 16
CONCURRENT_REQUESTS_PER_DOMAIN = 1
DOWNLOAD_DELAY = 1

# Disable cookies (enabled by default)
#COOKIES_ENABLED = False

# Disable Telnet Console (enabled by default)
#TELNETCONSOLE_ENABLED = False

# Override the default request headers:
# FIXME: replace this with my browser headers
DEFAULT_REQUEST_HEADERS = {
   "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
   "Accept-Encoding": "gzip, deflate, br, zstd",
   "Accept-Language": "en-US,en;q=0.9",
   "Cookie": '_tracking_session=392ed65d-e415-44a8-b21e-4353624a47ee; GETAFREE_JOB_SEARCH=[{"keyword":"","location":{"country":"","vicinity":"","lat":"","lon":""}}]; session2=b8638d6ba97766a0f043ae65d7cfc0d250755660a25dcd2e7e7e1d229e6934f891a61cc6bbba301b; uniform_id_linked=linked; XSRF-TOKEN=SfWrOkwYf6YmnjUJzx6U81MnnLXrSN0DYOyuAppHzbHokWN16eF2Jn9BnJtA2HJR; requires_gdpr=false; g_state={"i_l":0,"i_ll":1794143183936,"i_e":{"enable_itp_optimization":24},"i_et":1794143183936}; GETAFREE_USER_ID=76616619; GETAFREE_AUTH_HASH_V2=1NLKpbWFfFKSFscvjVsSHoMs3PTFufsE%2B68zhKmNTiA%3D; GETAFREE_NOTNEW=true; GETAFREE_LANGUAGE=en; qfence=eyJhbGciOiJIUzI1NiIsInR5cCI6IkZyZWVsYW5jZXJcXEdBRlxcQ29yZVxcSldUXFxKV1QifQ.eyI3NjYxNjYxOSI6MTc5NDE0MzMwNywic3ViIjoicXVpY2tsb2dpbmZlbmNlIiwiaWF0IjoxNzk0MTQzMzA3fQ.Ls0gbqAGPPfGXV7IEfKToL8ubhRyXxj1D-jCecZFFqM; USER_LANGUAGE_SEARCH_FILTER=en',
   "Priority": "u=0, i",
   "Set-Fetch-Dest": "document",
   "Set-Fetch-Mode": "navigate",
   "Set-Fetch-User": "?1",
   "Set-Gpc": "1",
   "Upgrade-Insecure-Requests": "1",
   "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/154.0.0.0 Safari/537.36",
}

# Enable or disable spider middlewares
# See https://docs.scrapy.org/en/latest/topics/spider-middleware.html
#SPIDER_MIDDLEWARES = {
#    "freelancer_scraper_project.middlewares.FreelancerScraperProjectSpiderMiddleware": 543,
#}

# Enable or disable downloader middlewares
# See https://docs.scrapy.org/en/latest/topics/downloader-middleware.html
DOWNLOADER_MIDDLEWARES = {
   "freelancer_scraper_project.middlewares.FreelancerScraperProjectDownloaderMiddleware": 543,
}

# Enable or disable extensions
# See https://docs.scrapy.org/en/latest/topics/extensions.html
#EXTENSIONS = {
#    "scrapy.extensions.telnet.TelnetConsole": None,
#}

# Configure item pipelines
# See https://docs.scrapy.org/en/latest/topics/item-pipeline.html
ITEM_PIPELINES = {
   "freelancer_scraper_project.pipelines.FreelancerScraperProjectPipeline": 300,
}

# Enable and configure the AutoThrottle extension (disabled by default)
# See https://docs.scrapy.org/en/latest/topics/autothrottle.html
# AUTOTHROTTLE_ENABLED = True
# The initial download delay
# AUTOTHROTTLE_START_DELAY = 1
# The maximum download delay to be set in case of high latencies
# AUTOTHROTTLE_MAX_DELAY = 60
# The average number of requests Scrapy should be sending in parallel to
# each remote server
#AUTOTHROTTLE_TARGET_CONCURRENCY = 1.0
# Enable showing throttling stats for every response received:
#AUTOTHROTTLE_DEBUG = False

# Enable and configure HTTP caching (disabled by default)
# See https://docs.scrapy.org/en/latest/topics/downloader-middleware.html#httpcache-middleware-settings
#HTTPCACHE_ENABLED = True
#HTTPCACHE_EXPIRATION_SECS = 0
#HTTPCACHE_DIR = "httpcache"
#HTTPCACHE_IGNORE_HTTP_CODES = []
#HTTPCACHE_STORAGE = "scrapy.extensions.httpcache.FilesystemCacheStorage"

# Set settings whose default value is deprecated to a future-proof value
FEED_EXPORT_ENCODING = "utf-8"
