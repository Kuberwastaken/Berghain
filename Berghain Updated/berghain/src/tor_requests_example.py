import requests

proxies = {
    'http': 'socks5h://127.0.0.1:9050',
    'https': 'socks5h://127.0.0.1:9050'
}

url = 'http://example.com'  # Change to your target URL
response = requests.get(url, proxies=proxies)
print(response.text)
