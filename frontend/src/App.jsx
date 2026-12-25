import { useEffect, useRef, useState } from 'react'
import * as api from './api'
const money = (v) => Number(v).toLocaleString('ru-RU') + ' ₽'
const date = (v) => new Date(v).toLocaleString('ru-RU', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
function left(endsAt, now) {
  let s = Math.max(0, Math.ceil((new Date(endsAt).getTime() - now) / 1000))
  if (!s) return 'Время вышло'
  const d = Math.floor(s / 86400), h = String(Math.floor((s % 86400) / 3600)).padStart(2, '0')
  const m = String(Math.floor((s % 3600) / 60)).padStart(2, '0')
  return (d ? `${d} д ` : '') + `${h}:${m}:${String(s % 60).padStart(2, '0')}`
}
function Countdown({ lot }) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t) }, [])
  const done = lot.ended || new Date(lot.endsAt).getTime() <= now
  return <span className="timer">{done ? 'Завершён' : left(lot.endsAt, now)}</span>
}
function LotCard({ lot, open }) {
  const click = (e) => { e.preventDefault(); open(lot.id) }
  return <article className="lot-card">
    <div className="card-top"><span>{lot.category}</span><span>{lot.ended ? 'Завершён' : 'Идут торги'}</span></div>
    <h3><a href="#" onClick={click}>{lot.title}</a></h3>
    <p className="desc">{lot.description || 'Без описания'}</p>
    <p className="muted">Продавец: {lot.sellerName}</p>
    <div className="card-price"><strong>{money(lot.price)}</strong><span>Ставок: {lot.bids.length}</span></div>
    <div className="card-bottom"><Countdown lot={lot} /><a href="#" onClick={click}>Открыть →</a></div>
  </article>
}
function CreateLot({ user, cats, close, done }) {
  const dialog = useRef(null)
  const [error, setError] = useState('')
  useEffect(() => dialog.current.showModal(), [])
  async function submit(e) {
    e.preventDefault()
    const f = new FormData(e.target)
    try {
      const lot = await api.createLot({
        userId: user.id, title: f.get('title').trim(), description: f.get('description').trim(),
        categoryId: Number(f.get('category')), startPrice: Number(f.get('price')),
        step: Number(f.get('step')), durationMinutes: Number(f.get('duration')),
      })
      done(lot.id)
    } catch (err) { setError(err.message) }
  }
  return <dialog ref={dialog} onCancel={close}>
    <div className="dialog-head"><h2>Новый лот</h2><button className="ghost" onClick={close}>×</button></div>
    <form onSubmit={submit}>
      <label>Название<input name="title" minLength={3} maxLength={100} required /></label>
      <label>Описание<textarea name="description" rows={3} maxLength={1000} /></label>
      <label>Категория<select name="category">{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      <div className="row">
        <label>Цена, ₽<input name="price" type="number" min="1" required /></label>
        <label>Шаг, ₽<input name="step" type="number" min="1" defaultValue="100" required /></label>
      </div>
      <label>Минут<input name="duration" type="number" min="1" max="10080" defaultValue="60" required /></label>
      {error && <p className="error">{error}</p>}
      <button>Создать лот</button>
    </form>
  </dialog>
}
export default function App() {
  const [user, setUser] = useState(() => JSON.parse(localStorage.getItem('auction_user') || 'null'))
  const [cats, setCats] = useState([])        // категории
  const [lots, setLots] = useState([])        // лоты каталога
  const [lot, setLot] = useState(null)        // открытый лот
  const [page, setPage] = useState('floor')   // 'floor' — каталог, 'lot' — один лот
  const [q, setQ] = useState('')              // поиск
  const [cat, setCat] = useState('')          // категория
  const [form, setForm] = useState(false)     // открыта форма лота
  const [error, setError] = useState('')
  const [v, setV] = useState(0)               // счётчик обновления
  const refresh = () => setV((x) => x + 1)
  const go = (p) => { setPage(p); setError('') }
  const open = (id) => { setLot({ id }); go('lot') }
  // 1. Категории — один раз
  useEffect(() => { api.getCategories().then(setCats).catch((e) => setError(e.message)) }, [])
  // 2. Загрузка данных страницы
  useEffect(() => {
    const t = setTimeout(async () => {
      try {
        if (page === 'floor') setLots(await api.getLots({ search: q.trim(), categoryId: cat ? Number(cat) : null }))
        if (page === 'lot') setLot(await api.getLot(lot.id))
      } catch (e) { setError(e.message) }
    }, 200)
    return () => clearTimeout(t)
  }, [page, q, cat, v, lot?.id])
  // 3. Автообновление раз в 5 секунд
  useEffect(() => { const t = setInterval(refresh, 5000); return () => clearInterval(t) }, [])
  async function login(e) {
    e.preventDefault()
    try {
      const data = await api.login(new FormData(e.target).get('name'))
      localStorage.setItem('auction_user', JSON.stringify(data))
      setUser(data)
    } catch (err) { setError(err.message) }
  }
  function logout() {
    localStorage.removeItem('auction_user')
    setUser(null)
    go('floor')
  }
  async function bid(e) {
    e.preventDefault()
    try {
      setLot(await api.placeBid(user.id, lot.id, Number(new FormData(e.target).get('amount'))))
      refresh()
    } catch (err) { setError(err.message) }
  }
  return <>
    <header><div className="container head">
      <a className="logo" href="#" onClick={(e) => { e.preventDefault(); go('floor') }}>Аукцион<span>.</span></a>
      <nav><button className={page === 'floor' ? 'on' : ''} onClick={() => go('floor')}>Все лоты</button></nav>
      {user ? <div className="user"><span>{user.name}</span><button className="ghost" onClick={logout}>Выйти</button></div>
        : <form className="user" onSubmit={login}><input name="name" placeholder="Ваше имя" minLength={2} maxLength={30} required /><button>Войти</button></form>}
      <button onClick={() => setForm(true)} disabled={!user}>+ Создать лот</button>
    </div></header>
    <main className="container">
      <div className="heading"><h1>{page === 'floor' ? 'Все лоты' : 'Лот'}</h1></div>
      {error && <div className="box error">{error}</div>}
      {page === 'floor' && <>
        <div className="filters">
          <label>Название<input value={q} placeholder="Поиск лота" onChange={(e) => setQ(e.target.value)} /></label>
          <label>Категория<select value={cat} onChange={(e) => setCat(e.target.value)}><option value="">Все категории</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        </div>
        {lots.length ? <div className="grid">{lots.map((l) => <LotCard key={l.id} lot={l} open={open} />)}</div> : <p className="box">Лотов не найдено.</p>}
      </>}
      {page === 'lot' && <>
        <a className="back" href="#" onClick={(e) => { e.preventDefault(); go('floor') }}>← Все лоты</a>
        {!lot?.title ? <p className="box">Загрузка лота…</p> : <>
          <div className="heading"><p>{lot.category} · Лот № {lot.id}</p><h1>{lot.title}</h1></div>
          <div className="lot-layout">
            <section className="panel">
              <h2>О лоте</h2>
              <p className="desc">{lot.description || 'Описание не добавлено.'}</p>
              <dl>
                <div><dt>Продавец</dt><dd>{lot.sellerName}</dd></div>
                <div><dt>Цена</dt><dd>{money(lot.price)}</dd></div>
                <div><dt>Шаг</dt><dd>{money(lot.step)}</dd></div>
                <div><dt>Окончание</dt><dd>{date(lot.endsAt)}</dd></div>
              </dl>
            </section>
            <section className="panel">
              <h2>{lot.ended ? 'Итоговая цена' : 'Текущая цена'}</h2>
              <p className="price">{money(lot.price)}</p>
              <Countdown lot={lot} />
              {lot.ended ? <p className="box">{lot.leaderName ? `Победитель: ${lot.leaderName}` : 'Торги завершены без ставок.'}</p>
                : !user ? <p className="box">Войдите, чтобы делать ставки.</p>
                : user.id === lot.sellerId ? <p className="box">Это ваш лот.</p>
                : user.id === lot.leaderId ? <p className="box">Ваша ставка уже лидирует.</p>
                : <form className="bid" onSubmit={bid}>
                    <label>Ваша ставка, ₽<input name="amount" type="number" min={lot.minBid} placeholder={String(lot.minBid)} required /></label>
                    <p className="muted">Минимальная ставка: {money(lot.minBid)}</p>
                    <button>Сделать ставку</button>
                  </form>}
            </section>
          </div>
          <section className="panel history">
            <h2>История ставок <span className="muted">({lot.bids.length})</span></h2>
            {lot.bids.length
              ? <table><thead><tr><th>Участник</th><th>Сумма</th><th>Дата</th></tr></thead><tbody>{lot.bids.map((b) => <tr key={b.id}><td>{b.userName}</td><td>{money(b.amount)}</td><td>{date(b.createdAt)}</td></tr>)}</tbody></table>
              : <p className="muted">Ставок пока нет.</p>}
          </section>
        </>}
      </>}
    </main>
    {form && user && <CreateLot user={user} cats={cats} close={() => setForm(false)} done={(id) => { setForm(false); open(id); refresh() }} />}
  </>
}
