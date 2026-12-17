import qrcode

url = "https://github.com/bearGRIZZLY13/go-online-game"
img = qrcode.make(url)
img.save("qr_github.png")
print("QR-код сохранён в qr_github.png")
