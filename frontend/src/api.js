// Адрес GraphQL; в dev-режиме Vite проксирует /graphql на порт 8000.
const URL = import.meta.env.VITE_API_URL || '/graphql'

export async function gql(query, variables = {}) {
  let res
  try {
    res = await fetch(URL, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query, variables }) })
  } catch { throw new Error('Сервер не отвечает. Запустите Python-сервер на порту 8000.') }
  const json = await res.json()
  if (json.errors?.length) throw new Error(json.errors[0].message)
  return json.data
}

// Общие поля лота для всех запросов.
const LOT = `id title description price step minBid endsAt ended category sellerId sellerName leaderId leaderName bids { id amount userName createdAt }`

export const getCategories = () => gql(`query { categories { id name } }`).then((d) => d.categories)
export const getLots = (f = {}) => gql(
  `query Lots($categoryId: Int, $search: String, $status: String, $sellerId: Int, $bidderId: Int) { lots(categoryId: $categoryId, search: $search, status: $status, sellerId: $sellerId, bidderId: $bidderId) { ${LOT} } }`,
  { search: '', status: 'all', ...f },
).then((d) => d.lots)
export const getLot = (id) => gql(`query Lot($id: Int!) { lot(id: $id) { ${LOT} } }`, { id }).then((d) => d.lot)
export const login = (name) => gql(`mutation Login($name: String!) { login(name: $name) { id name } }`, { name }).then((d) => d.login)
export const createLot = (input) => gql(
  `mutation CreateLot($userId: Int!, $title: String!, $description: String!, $categoryId: Int!, $startPrice: Int!, $step: Int!, $durationMinutes: Int!) { createLot(userId: $userId, title: $title, description: $description, categoryId: $categoryId, startPrice: $startPrice, step: $step, durationMinutes: $durationMinutes) { id } }`,
  input,
).then((d) => d.createLot)
export const placeBid = (userId, lotId, amount) => gql(
  `mutation PlaceBid($userId: Int!, $lotId: Int!, $amount: Int!) { placeBid(userId: $userId, lotId: $lotId, amount: $amount) { ${LOT} } }`,
  { userId, lotId, amount },
).then((d) => d.placeBid)
