# BCS Smart Sheet & Newspaper Prep (Streamlit App)

ফোনে এবং পিসিতে ব্যবহার করার জন্য **GitHub + Streamlit Cloud** রেডি অ্যাপ।

## যা যা থাকছে
- **📰 Newspaper Pre-Read & Writing Prep:** যেকোনো পত্রিকার নিউজ দিলে তা পড়ার আগে প্রয়োজনীয় Background, Core Issue, কঠিন টার্ম/সংস্থা, তথ্য-উপাত্ত/নীতি সংযোগ এবং Editorial Vocabulary ও BCS Written (Hook + Transitions + Conclusion) তৈরি করে দেয়।
- **📄 Full PDF / Text Extract:** যেকোনো PDF, ছবি বা টেক্সটের সব তথ্য নিয়ে BCS Intelligence স্টাইলে শিট বানায়।
- **★ VVI Important Lines:** সবচেয়ে গুরুত্বপূর্ণ লাইনগুলো আলাদা করে হাইলাইট করে।
- **🇬🇧 English Focus:** ইংরেজি শিটে Grammar Rules ও Vocabulary টেবিল যুক্ত করে।
- **🙈 Recall Mode, MCQ Quiz ও Mnemonics:** উত্তর লুকিয়ে রিভিশন, ৫টি MCQ টেস্ট ও মনে রাখার ছন্দ।
- **⚙️ Custom Model & API URL:** ডিফল্ট `gemini-3.5-flash-lite` এবং কাস্টম API Base URL সাপোর্ট।

---

## GitHub + Streamlit দিয়ে ফোনে চালানোর নিয়ম

1. **GitHub-এ নতুন Repository বানান** (যেমন: `bcs-smart-sheet`)।
2. `bcs-streamlit-app` ফোল্ডারের ভেতরের সব ফাইল (`streamlit_app.py`, `requirements.txt`, `.streamlit/config.toml`, `README.md`) ওই GitHub repo-তে আপলোড/পুশ করুন।
3. [share.streamlit.io](https://share.streamlit.io)-তে আপনার GitHub অ্যাকাউন্ট দিয়ে লগইন করুন → **Create app** → আপনার repo সিলেক্ট করে Main file path দিন `streamlit_app.py` → **Deploy**!
4. *(ঐচ্ছিক)* বারবার API Key না দিতে চাইলে Streamlit App Settings → **Secrets**-এ যোগ করুন:
   ```toml
   GEMINI_API_KEY = "আপনার_GEMINI_API_KEY"
   ```
5. Deploy হয়ে গেলে যে লিংক পাবেন, সেটা আপনার **ফোনের Chrome/Safari-তে "Add to Home Screen"** করে নিলেই একদম মোবাইল অ্যাপের মতো ব্যবহার করতে পারবেন!
