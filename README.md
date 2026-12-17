PYTHON-FINAL-PROJECT/
├── README.md
├── backend/                  # Python
│   ├── main.py  config.py  database.py  utils.py  schema.py
│   ├── requirements.txt  .env
│   ├── models/   (user, category, lot, bid)
│   ├── routers/  (ws.py)
│   └── services/ (connection_manager.py, auction.py)
└── frontend/                 # React
    ├── package.json  vite.config.js  index.html  .env
    └── src/
        ├── api/       (apollo.js, queries.js)
        ├── realtime/  (Realtime.jsx)
        ├── components/(Header, LotCard, CreateLotModal)
        ├── pages/     (Floor, LotPage, MyPaddle)   ← 3 экрана
        └── ui/ lib/   (Toast, bits, sound, format)