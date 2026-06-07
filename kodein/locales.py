"""Indonesian / English strings for the Kodein bot.

Money values are passed in already formatted (e.g. "Rp10.000"), so templates use
plain {money}/{price}/{balance} placeholders without currency formatting.
"""

TEXTS = {
    "id": {
        "flag": "🇮🇩",
        "lang_name": "Indonesia",
        # main menu
        "welcome_title": "{brand}",
        "greeting": "{greet}, {name}!",
        "good_morning": "🌅 Selamat pagi",
        "good_afternoon": "☀️ Selamat siang",
        "good_evening": "🌙 Selamat malam",
        "id_line": "🆔 ID: {uid}",
        "balance_line": "💵 Saldo: {balance}",
        "spent_line": "🛒 Total belanja: {spent}",
        "orders_line": "🧾 Total pesanan: {orders} pesanan",
        "contact_admin": "✈️ Hubungi Admin: @{admin}",
        "choose_function": "👇 Pilih menu di bawah:",
        # buttons
        "btn_products": "🛒 Produk",
        "btn_deposit": "💵 Deposit",
        "btn_history": "🧾 Riwayat",
        "btn_support": "💬 Bantuan",
        "btn_notifications": "🔔 Notifikasi",
        "btn_language": "🌐 Bahasa",
        "btn_back": "« Kembali",
        "btn_reload": "🔄 Muat ulang",
        "btn_cancel": "❌ Batal",
        # products
        "products_title": "🛒 KATEGORI PRODUK",
        "products_choose": "Pilih produk untuk dibeli:",
        "out_of_stock_tag": "❌",
        "in_stock_tag": "✅",
        "product_detail": (
            "{emoji}{name}\n\n"
            "💵 Harga: {price}\n"
            "📦 Stok: {stock}\n"
            "💰 Saldo kamu: {balance}\n\n"
            "Pilih metode pembayaran di bawah."
        ),
        "btn_buy_balance": "💰 Pakai saldo",
        "btn_buy_qris": "📲 Bayar sekarang (QRIS)",
        "buy_success": (
            "✅ Pembelian berhasil!\n\n"
            "{emoji}{name}\n"
            "💵 Dibayar: {price}\n"
            "💰 Sisa saldo: {balance}\n\n"
            "🎁 Produk kamu:\n<code>{content}</code>"
        ),
        "buy_success_qris": (
            "✅ Pembayaran berhasil!\n\n"
            "{emoji}{name}\n"
            "💵 Dibayar: {price}\n\n"
            "🎁 Produk kamu:\n<code>{content}</code>"
        ),
        "buy_no_stock": "❌ Maaf, produk ini sedang habis.",
        "buy_no_balance": (
            "⚠️ Saldo tidak cukup.\n\n"
            "Harga: {price}\nSaldo kamu: {balance}\n\n"
            "Silakan 💵 Deposit dulu, atau gunakan 📲 Bayar sekarang (QRIS)."
        ),
        # deposit / qris payment
        "deposit_title": "💲 DEPOSIT",
        "deposit_prompt": "💬 Masukkan jumlah yang ingin di-deposit (contoh 50000):",
        "deposit_min": "» Minimum: {min}",
        "deposit_invalid": "⚠️ Jumlah tidak valid. Kirim angka, contoh 50000.",
        "deposit_too_low": "⚠️ Jumlah di bawah minimum {min}.",
        "deposit_creating": "⏳ Membuat pembayaran QRIS...",
        "qris_info": (
            "🏦 PEMBAYARAN QRIS\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "🧾 Order ID: <code>{order_id}</code>\n"
            "💵 Jumlah: {amount}\n"
            "🧾 Biaya: {fee}\n"
            "💰 Total bayar: <b>{total}</b>\n"
            "⏳ Berlaku: {minutes} menit\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "📲 Scan QRIS di atas pakai e-wallet atau m-banking apa saja.\n"
            "✅ Otomatis diproses setelah pembayaran masuk."
        ),
        "btn_cancel_deposit": "❌ Batalkan",
        "btn_i_paid": "✅ Saya sudah bayar / Cek",
        "deposit_cancelled": "❌ Pembayaran dibatalkan.",
        "deposit_pending": (
            "⏳ Pembayaran belum terdeteksi.\n"
            "Jika sudah membayar, tunggu sebentar lalu cek lagi."
        ),
        "deposit_done": (
            "✅ Deposit berhasil!\n\n"
            "💵 Ditambahkan: {amount}\n"
            "💰 Saldo baru: {balance}"
        ),
        "deposit_expired": "⌛ Permintaan ini sudah kedaluwarsa. Silakan buat baru.",
        "deposit_error": "⚠️ Gagal membuat pembayaran. Coba lagi nanti atau hubungi bantuan.",
        # history
        "history_title": "🧾 RIWAYAT PESANAN",
        "history_empty": "Kamu belum punya pesanan.",
        "history_item": "{emoji}{name} — {price}\n<code>{content}</code>",
        "btn_deposit_history": "💵 Riwayat deposit",
        "dephistory_title": "💵 RIWAYAT DEPOSIT",
        "dephistory_empty": "Belum ada deposit.",
        "depstatus_pending": "Menunggu",
        "depstatus_completed": "Berhasil",
        "depstatus_expired": "Kedaluwarsa",
        "depstatus_cancelled": "Dibatalkan",
        # SMM services
        "smm_detail": (
            "{emoji}{name}\n\n"
            "💵 Harga per 1000: {price1k}\n"
            "📊 Min: {min} · Max: {max}\n"
            "{refill_line}"
            "💰 Saldo kamu: {balance}\n\n"
            "{desc}"
        ),
        "smm_refill_yes": "♻️ Garansi refill: Ya\n",
        "smm_refill_no": "",
        "btn_order_smm": "🛒 Pesan sekarang",
        "smm_ask_target": (
            "🔗 Kirim <b>link/target</b> untuk pesanan ini\n"
            "(contoh: link profil, postingan, atau username):"
        ),
        "smm_ask_quantity": (
            "🔢 Masukkan <b>jumlah</b> ({min} - {max}):"
        ),
        "smm_qty_invalid": "⚠️ Jumlah tidak valid. Kirim angka antara {min} dan {max}.",
        "smm_confirm": (
            "🧾 KONFIRMASI PESANAN\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "{emoji}{name}\n"
            "🔗 Target: <code>{target}</code>\n"
            "🔢 Jumlah: {qty}\n"
            "💵 Total: <b>{price}</b>\n"
            "💰 Saldo kamu: {balance}\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "Saldo akan dipotong dan pesanan diteruskan ke penyedia."
        ),
        "btn_confirm_order": "✅ Konfirmasi & bayar pakai saldo",
        "smm_no_balance": (
            "⚠️ Saldo tidak cukup.\n\n"
            "Total: {price}\nSaldo kamu: {balance}\n\n"
            "Silakan 💵 Deposit dulu."
        ),
        "smm_creating": "⏳ Memproses pesanan ke penyedia...",
        "smm_order_ok": (
            "✅ Pesanan dibuat!\n\n"
            "{emoji}{name}\n"
            "🔗 Target: <code>{target}</code>\n"
            "🔢 Jumlah: {qty}\n"
            "💵 Dibayar: {price}\n"
            "🧾 ID Pesanan: <code>{order_id}</code>\n"
            "💰 Sisa saldo: {balance}\n\n"
            "Pantau status di menu 🧾 Riwayat."
        ),
        "smm_order_failed": (
            "⚠️ Gagal membuat pesanan ke penyedia. "
            "Saldo kamu sudah dikembalikan. Coba lagi nanti atau hubungi bantuan."
        ),
        "smm_cancelled": "❌ Pesanan dibatalkan.",
        "smm_misconfigured": (
            "⚠️ Produk ini belum dikonfigurasi dengan benar (harga belum diatur). "
            "Mohon hubungi admin."
        ),
        # SMM order history / refill
        "smm_history_title": "🚀 PESANAN LAYANAN",
        "smm_history_empty": "Belum ada pesanan layanan.",
        "smm_history_item": (
            "{icon} {name}\n"
            "🔗 <code>{target}</code> · 🔢 {qty}\n"
            "💵 {price} · {status} · {when}"
        ),
        "btn_smm_history": "🚀 Pesanan layanan",
        "btn_refill": "♻️ Refill #{id}",
        "refill_requested": "✅ Permintaan refill dikirim. Penyedia akan memprosesnya.",
        "refill_already": "♻️ Refill untuk pesanan ini sudah pernah diminta.",
        "refill_not_eligible": "⚠️ Pesanan ini tidak memenuhi syarat refill.",
        "refill_failed": "⚠️ Gagal meminta refill. Coba lagi nanti atau hubungi bantuan.",
        "smmstatus_pending": "Menunggu",
        "smmstatus_processing": "Diproses",
        "smmstatus_completed": "Selesai",
        "smmstatus_partial": "Sebagian",
        "smmstatus_canceled": "Dibatalkan",
        "smmstatus_refunded": "Dikembalikan",
        "banned_alert": "🚫 Akun kamu diblokir. Hubungi admin.",
        "rate_limit_alert": "⏳ Terlalu cepat, mohon tunggu sebentar.",
        "generic_error": "⚠️ Terjadi kesalahan. Coba lagi atau hubungi admin.",
        # support
        "support_title": "💬 Bantuan Pelanggan",
        "support_body": (
            "✈️ Hubungi Admin: @{admin}\n\n"
            "Tekan tombol di bawah untuk menghubungi bantuan:"
        ),
        "btn_contact_support": "💬 Hubungi bantuan",
        # notifications
        "notif_title": "🔔 Notifikasi",
        "notif_body": "Tidak ada notifikasi baru. Pantau terus untuk promo dan update!",
        "notif_body_channel": "Semua pembelian dan update diumumkan di channel kami. Tekan tombol di bawah untuk bergabung:",
        "btn_view_channel": "📢 Buka channel",
        # language
        "lang_title": "🌐 BAHASA",
        "lang_current": "Bahasa saat ini: {flag} {name}",
        "lang_choose": "Pilih bahasa:",
        "lang_changed": "✅ Bahasa diubah ke {flag} {name}.",
    },
    "en": {
        "flag": "🇺🇸",
        "lang_name": "English",
        "welcome_title": "{brand}",
        "welcome_subtitle": "👑 Trusted digital asset service 👑",
        "greeting": "{greet}, {name}!",
        "good_morning": "🌅 Good morning",
        "good_afternoon": "☀️ Good afternoon",
        "good_evening": "🌙 Good evening",
        "id_line": "🆔 ID: {uid}",
        "balance_line": "💵 Balance: {balance}",
        "spent_line": "🛒 Total spent: {spent}",
        "orders_line": "🧾 Total orders: {orders} orders",
        "contact_admin": "✈️ Contact Admin: @{admin}",
        "choose_function": "👇 Choose a function below:",
        "btn_products": "🛒 Products",
        "btn_deposit": "💵 Deposit",
        "btn_history": "🧾 History",
        "btn_support": "💬 Support",
        "btn_notifications": "🔔 Notifications",
        "btn_language": "🌐 Language",
        "btn_back": "« Back",
        "btn_reload": "🔄 Reload",
        "btn_cancel": "❌ Cancel",
        "products_title": "🛒 PRODUCT CATEGORIES",
        "products_choose": "Choose a product to buy:",
        "out_of_stock_tag": "❌",
        "in_stock_tag": "✅",
        "product_detail": (
            "{emoji}{name}\n\n"
            "💵 Price: {price}\n"
            "📦 In stock: {stock}\n"
            "💰 Your balance: {balance}\n\n"
            "Choose a payment method below."
        ),
        "btn_buy_balance": "💰 Use balance",
        "btn_buy_qris": "📲 Pay now (QRIS)",
        "buy_success": (
            "✅ Purchase successful!\n\n"
            "{emoji}{name}\n"
            "💵 Paid: {price}\n"
            "💰 Balance left: {balance}\n\n"
            "🎁 Your item:\n<code>{content}</code>"
        ),
        "buy_success_qris": (
            "✅ Payment successful!\n\n"
            "{emoji}{name}\n"
            "💵 Paid: {price}\n\n"
            "🎁 Your item:\n<code>{content}</code>"
        ),
        "buy_no_stock": "❌ Sorry, this product is out of stock.",
        "buy_no_balance": (
            "⚠️ Insufficient balance.\n\n"
            "Price: {price}\nYour balance: {balance}\n\n"
            "Please use 💵 Deposit, or 📲 Pay now (QRIS)."
        ),
        "deposit_title": "💲 DEPOSIT",
        "deposit_prompt": "💬 Enter the amount you want to deposit (e.g. 50000):",
        "deposit_min": "» Minimum: {min}",
        "deposit_invalid": "⚠️ Invalid amount. Please send a number, e.g. 50000.",
        "deposit_too_low": "⚠️ Amount is below the minimum of {min}.",
        "deposit_creating": "⏳ Creating your QRIS payment...",
        "qris_info": (
            "🏦 QRIS PAYMENT\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "🧾 Order ID: <code>{order_id}</code>\n"
            "💵 Amount: {amount}\n"
            "🧾 Fee: {fee}\n"
            "💰 Total to pay: <b>{total}</b>\n"
            "⏳ Expires in: {minutes} minutes\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "📲 Scan the QRIS code above with any e-wallet or mobile banking app.\n"
            "✅ Processed automatically once paid."
        ),
        "btn_cancel_deposit": "❌ Cancel",
        "btn_i_paid": "✅ I have paid / Check",
        "deposit_cancelled": "❌ Payment cancelled.",
        "deposit_pending": (
            "⏳ Payment not detected yet.\n"
            "If you have paid, please wait a moment and check again."
        ),
        "deposit_done": (
            "✅ Deposit confirmed!\n\n"
            "💵 Added: {amount}\n"
            "💰 New balance: {balance}"
        ),
        "deposit_expired": "⌛ This request has expired. Please create a new one.",
        "deposit_error": "⚠️ Failed to create payment. Please try again later or contact support.",
        "history_title": "🧾 ORDER HISTORY",
        "history_empty": "You have no orders yet.",
        "history_item": "{emoji}{name} — {price}\n<code>{content}</code>",
        "btn_deposit_history": "💵 Deposit history",
        "dephistory_title": "💵 DEPOSIT HISTORY",
        "dephistory_empty": "No deposits yet.",
        "depstatus_pending": "Pending",
        "depstatus_completed": "Completed",
        "depstatus_expired": "Expired",
        "depstatus_cancelled": "Cancelled",
        # SMM services
        "smm_detail": (
            "{emoji}{name}\n\n"
            "💵 Price per 1000: {price1k}\n"
            "📊 Min: {min} · Max: {max}\n"
            "{refill_line}"
            "💰 Your balance: {balance}\n\n"
            "{desc}"
        ),
        "smm_refill_yes": "♻️ Refill guarantee: Yes\n",
        "smm_refill_no": "",
        "btn_order_smm": "🛒 Order now",
        "smm_ask_target": (
            "🔗 Send the <b>link/target</b> for this order\n"
            "(e.g. profile link, post, or username):"
        ),
        "smm_ask_quantity": "🔢 Enter the <b>quantity</b> ({min} - {max}):",
        "smm_qty_invalid": "⚠️ Invalid quantity. Send a number between {min} and {max}.",
        "smm_confirm": (
            "🧾 ORDER CONFIRMATION\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "{emoji}{name}\n"
            "🔗 Target: <code>{target}</code>\n"
            "🔢 Quantity: {qty}\n"
            "💵 Total: <b>{price}</b>\n"
            "💰 Your balance: {balance}\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "Your balance will be charged and the order sent to the provider."
        ),
        "btn_confirm_order": "✅ Confirm & pay with balance",
        "smm_no_balance": (
            "⚠️ Insufficient balance.\n\n"
            "Total: {price}\nYour balance: {balance}\n\n"
            "Please 💵 Deposit first."
        ),
        "smm_creating": "⏳ Sending order to the provider...",
        "smm_order_ok": (
            "✅ Order created!\n\n"
            "{emoji}{name}\n"
            "🔗 Target: <code>{target}</code>\n"
            "🔢 Quantity: {qty}\n"
            "💵 Paid: {price}\n"
            "🧾 Order ID: <code>{order_id}</code>\n"
            "💰 Remaining balance: {balance}\n\n"
            "Track status in the 🧾 History menu."
        ),
        "smm_order_failed": (
            "⚠️ Failed to create the order with the provider. "
            "Your balance has been refunded. Try again later or contact support."
        ),
        "smm_cancelled": "❌ Order cancelled.",
        "smm_misconfigured": (
            "⚠️ This product is not configured correctly (price not set). "
            "Please contact the admin."
        ),
        # SMM order history / refill
        "smm_history_title": "🚀 SERVICE ORDERS",
        "smm_history_empty": "No service orders yet.",
        "smm_history_item": (
            "{icon} {name}\n"
            "🔗 <code>{target}</code> · 🔢 {qty}\n"
            "💵 {price} · {status} · {when}"
        ),
        "btn_smm_history": "🚀 Service orders",
        "btn_refill": "♻️ Refill #{id}",
        "refill_requested": "✅ Refill request sent. The provider will process it.",
        "refill_already": "♻️ A refill was already requested for this order.",
        "refill_not_eligible": "⚠️ This order is not eligible for refill.",
        "refill_failed": "⚠️ Failed to request refill. Try again later or contact support.",
        "smmstatus_pending": "Pending",
        "smmstatus_processing": "Processing",
        "smmstatus_completed": "Completed",
        "smmstatus_partial": "Partial",
        "smmstatus_canceled": "Canceled",
        "smmstatus_refunded": "Refunded",
        "banned_alert": "🚫 Your account is banned. Contact admin.",
        "rate_limit_alert": "⏳ Too fast, please wait a moment.",
        "generic_error": "⚠️ Something went wrong. Please try again or contact admin.",
        "support_title": "💬 Customer Support",
        "support_body": (
            "✈️ Contact Admin: @{admin}\n\n"
            "Press the button below to contact support:"
        ),
        "btn_contact_support": "💬 Contact support",
        "notif_title": "🔔 Notifications",
        "notif_body": "No new notifications. Stay tuned for promos and updates!",
        "notif_body_channel": "All purchases and updates are announced in our channel. Tap below to join:",
        "btn_view_channel": "📢 Open channel",
        "lang_title": "🌐 LANGUAGE",
        "lang_current": "Current language: {flag} {name}",
        "lang_choose": "Choose language:",
        "lang_changed": "✅ Language changed to {flag} {name}.",
    },
}


def t(lang: str, key: str, **kwargs) -> str:
    lang = lang if lang in TEXTS else "id"
    template = TEXTS[lang].get(key) or TEXTS["id"].get(key, key)
    return template.format(**kwargs) if kwargs else template
