import express from 'express'
import cors from 'cors'
import dotenv from 'dotenv'
import { pool } from './db.js'

dotenv.config()

const app = express()
const port = process.env.PORT || 3001

// 目錄中保留顯示的停售商品（2 Chang、17 Alice Mutton）；其餘停售商品不列出
const VISIBLE_DISCONTINUED_IDS = [2, 17]

// 庫存低於此數量（箱）時自動向供應商叫貨；需與 06_backend/app/stock.py 一致
const LOW_STOCK = 5

// 單一商品最多可超出庫存訂購的箱數，更多需聯絡負責員工；需與 05_frontend/src/data/mockData.js 一致
const MAX_OVER_STOCK = 10

// 依送貨縣市找出轄區負責員工；縣市不存在或無人負責時回傳 undefined
async function findRepresentative(db, territoryId) {
  const result = await db.query(
    `
      SELECT t.territory_description AS county, e.employee_id, e.first_name, e.last_name, e.title, e.extension
      FROM territories t
      JOIN employee_territories et ON et.territory_id = t.territory_id
      JOIN employees e ON e.employee_id = et.employee_id
      WHERE t.territory_id = $1 AND t.territory_id LIKE 'TW-%'
      ORDER BY et.employee_id
      LIMIT 1
    `,
    [String(territoryId)]
  )
  return result.rows[0]
}

// 從庫存扣除訂購數量，回傳實際配到的數量（庫存不足時小於 qty，其餘待補貨）
async function allocateStock(client, productId, qty) {
  const stockRes = await client.query(
    'SELECT product_name, units_in_stock FROM products WHERE product_id = $1 FOR UPDATE',
    [productId]
  )
  const stock = Number(stockRes.rows[0]?.units_in_stock ?? 0)
  if (qty - stock > MAX_OVER_STOCK) {
    const err = new Error(
      `${stockRes.rows[0]?.product_name || `Product #${productId}`}: you can order at most ${stock + MAX_OVER_STOCK} cases online. Please contact your sales representative for larger orders.`
    )
    err.status = 400
    throw err
  }
  const allocated = Math.min(stock, qty)
  await client.query('UPDATE products SET units_in_stock = $2 WHERE product_id = $1', [
    productId,
    stock - allocated
  ])

  if (stock - allocated < LOW_STOCK) {
    // 已有未到貨的叫貨單時略過（uq_supply_requests_open）
    const supplyRes = await client.query(
      `
        INSERT INTO supply_requests (product_id, supplier_id, quantity)
        SELECT product_id, supplier_id, restock_qty
        FROM products
        WHERE product_id = $1 AND discontinued = 0 AND supplier_id IS NOT NULL
        ON CONFLICT DO NOTHING
        RETURNING quantity
      `,
      [productId]
    )
    if (supplyRes.rows.length > 0) {
      await client.query(
        'UPDATE products SET units_on_order = COALESCE(units_on_order, 0) + $2 WHERE product_id = $1',
        [productId, supplyRes.rows[0].quantity]
      )
    }
  }
  return allocated
}

app.use(cors())
app.use(express.json())

app.get('/api/health', async (req, res) => {
  try {
    const result = await pool.query('SELECT NOW() AS now, COUNT(*) AS product_count FROM products')
    res.json({
      ok: true,
      dbTime: result.rows[0].now,
      productCount: Number(result.rows[0].product_count)
    })
  } catch (err) {
    console.error('DB health check failed:', err)
    res.status(500).json({ ok: false, error: err.message })
  }
})

app.get('/api/products', async (req, res) => {
  try {
    const sql = `
      SELECT
        p.product_id,
        p.product_name,
        p.category_id,
        c.category_name,
        p.quantity_per_unit,
        p.unit_price,
        p.units_in_stock,
        p.discontinued,
        p.sku,
        p.temp_zone,
        -- 叫貨中的數量扣掉所有未出貨訂單的缺口後，還能供新訂單使用的箱數
        GREATEST(0, COALESCE(r.quantity, 0) + COALESCE(p.units_in_stock, 0) - COALESCE((
          SELECT SUM(d.quantity - COALESCE(d.allocated_qty, 0))
          FROM order_details d
          JOIN orders o ON o.order_id = d.order_id
          WHERE d.product_id = p.product_id AND o.shipped_date IS NULL
        ), 0)) AS incoming
      FROM products p
      LEFT JOIN categories c ON p.category_id = c.category_id
      LEFT JOIN supply_requests r ON r.product_id = p.product_id AND r.status = 'ordered'
      WHERE p.discontinued = 0 OR p.product_id = ANY($1::int[])
      ORDER BY p.product_id ASC
    `
    const result = await pool.query(sql, [VISIBLE_DISCONTINUED_IDS])
    const products = result.rows.map((row) => ({
      id: `NW-PRD-${row.product_id}`,
      productId: row.product_id,
      sku: row.sku || `SKU-${String(row.product_id).padStart(5, '0')}`,
      name: row.product_name,
      category: row.category_name || 'General',
      categoryId: row.category_id,
      tempZone: row.temp_zone || 'ambient',
      unitPrice: Number(row.unit_price ?? 0),
      stock: Number(row.units_in_stock ?? 0),
      incoming: Number(row.incoming),
      spec: row.quantity_per_unit || 'Standard Case',
      discontinued: Boolean(row.discontinued)
    }))

    res.json({ ok: true, data: products })
  } catch (err) {
    console.error('GET /api/products failed:', err)
    res.status(500).json({ ok: false, error: err.message || String(err) })
  }
})

// 只提供公司分機，不公開員工住家電話
app.get('/api/representatives/:territoryId', async (req, res) => {
  try {
    const rep = await findRepresentative(pool, req.params.territoryId)
    if (!rep) {
      return res.status(404).json({ ok: false, error: 'No representative found for this county.' })
    }
    res.json({
      ok: true,
      data: {
        name: `${rep.first_name} ${rep.last_name}`,
        title: rep.title,
        extension: rep.extension,
        county: rep.county
      }
    })
  } catch (err) {
    console.error('GET /api/representatives failed:', err)
    res.status(500).json({ ok: false, error: err.message || String(err) })
  }
})

app.post('/api/orders', async (req, res) => {
  const client = await pool.connect()
  try {
    const {
      companyName,
      taxId,
      contactName,
      phone,
      address,
      territoryId,
      poNumber = '',
      requiredDate = '',
      shippingMethodId = '',
      shippingTitle = '',
      shippingFee = 0,
      paymentMethodId = 'gateway-card',
      paymentTitle = '',
      invoiceType = 'triplicate',
      items = [],
      totalBoxes = 0,
      grandTotal = 0
    } = req.body || {}

    if (!companyName || !taxId || !contactName || !phone || !address || !territoryId) {
      return res.status(400).json({ ok: false, error: 'Missing required buyer or delivery fields.' })
    }
    if (!/^\d{8}$/.test(String(taxId).trim())) {
      return res.status(400).json({ ok: false, error: 'Tax ID must be an 8-digit number.' })
    }
    if (!Array.isArray(items) || items.length === 0) {
      return res.status(400).json({ ok: false, error: 'Order items cannot be empty.' })
    }

    // 停售商品不可下單
    const productIds = items
      .map((item) => Number(item.productId ?? String(item.id || '').replace('NW-PRD-', '')))
      .filter(Number.isInteger)
    const discontinuedRes = await client.query(
      'SELECT product_name FROM products WHERE product_id = ANY($1::int[]) AND discontinued <> 0 ORDER BY product_id',
      [productIds]
    )
    if (discontinuedRes.rows.length > 0) {
      const names = discontinuedRes.rows.map((r) => r.product_name).join(', ')
      return res.status(400).json({ ok: false, error: `Discontinued items cannot be ordered: ${names}` })
    }

    // 依送貨縣市找出轄區負責員工
    const rep = await findRepresentative(client, territoryId)
    if (!rep) {
      return res.status(400).json({ ok: false, error: 'Delivery to the selected county is not available.' })
    }
    const { county, employee_id: employeeId } = rep

    await client.query('BEGIN')
    // order_id 與 customer_id 皆以目前最大值 + 1 產生，需避免同時下單取到相同編號
    await client.query("SELECT pg_advisory_xact_lock(hashtext('b2b_create_order'))")

    // 若 order_id 非自動遞增，改用 MAX(order_id) + 1 避免主鍵衝突
    const maxIdRes = await client.query('SELECT COALESCE(MAX(order_id), 10248)::int AS max_id FROM orders')
    const nextOrderId = Number(maxIdRes.rows[0]?.max_id || 10248) + 1

    // 以統編對應客戶；第一次下單的公司自動建立客戶資料（編號 T0001 起）
    const cleanTaxId = String(taxId).trim()
    const custRes = await client.query('SELECT customer_id FROM customers WHERE tax_id = $1', [cleanTaxId])
    let customerId = custRes.rows[0]?.customer_id
    if (!customerId) {
      const maxCustRes = await client.query(
        "SELECT COALESCE(MAX(SUBSTRING(customer_id FROM 2)::int), 0) AS max_no FROM customers WHERE customer_id ~ '^T[0-9]{4}$'"
      )
      customerId = `T${String(Number(maxCustRes.rows[0].max_no) + 1).padStart(4, '0')}`
      await client.query(
        `
          INSERT INTO customers (customer_id, company_name, contact_name, address, city, country, phone, tax_id)
          VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        `,
        [
          customerId,
          String(companyName).trim().slice(0, 40),
          String(contactName).trim().slice(0, 30),
          String(address).trim().slice(0, 60),
          county,
          'Taiwan',
          String(phone).trim().slice(0, 24),
          cleanTaxId
        ]
      )
    }

    const now = new Date()
    const todayStr = now.toISOString().slice(0, 10)
    const shipperByMethod = {
      'hct-ambient': 7,
      'dedicated-van': 8,
      'cold-chain': 9
    }
    const inferredShipVia =
      shipperByMethod[shippingMethodId] ||
      (/cold/i.test(shippingTitle) ? 9 : /express|van/i.test(shippingTitle) ? 8 : 7)

    const defaultLeadDays = inferredShipVia === 8 ? 1 : 3
    const defaultRequiredDate = new Date(now.getTime() + defaultLeadDays * 86400000)
      .toISOString()
      .slice(0, 10)
    const cleanRequiredDate = String(requiredDate || '').trim()
    const requiredDateStr =
      /^\d{4}-\d{2}-\d{2}$/.test(cleanRequiredDate) && cleanRequiredDate >= todayStr
        ? cleanRequiredDate
        : defaultRequiredDate

    const shipName = `${String(companyName).trim()} (${String(taxId).trim()}) - ${String(contactName).trim()}`.slice(0, 40)
    const shipAddress = `${String(address).trim()} [${String(phone).trim()}]`.slice(0, 60)
    const insertOrderSql = `
      INSERT INTO orders (
        order_id,
        customer_id,
        order_date,
        required_date,
        ship_via,
        freight,
        ship_name,
        ship_address,
        status,
        po_number,
        payment_method,
        invoice_type,
        grand_total,
        employee_id,
        ship_city,
        ship_country
      )
      VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
      RETURNING *
    `

    const orderResult = await client.query(insertOrderSql, [
      nextOrderId,
      customerId,
      todayStr,
      requiredDateStr,
      inferredShipVia,
      Number(shippingFee) || 0,
      shipName,
      shipAddress,
      'PENDING_PAYMENT',
      String(poNumber).trim() || null,
      paymentMethodId,
      invoiceType,
      Number(grandTotal) || 0,
      employeeId,
      county,
      'Taiwan'
    ])

    const savedOrder = orderResult.rows[0]

    const orderLines = items
      .map((item) => ({
        pid: Number(item.productId ?? String(item.id || '').replace('NW-PRD-', '')),
        qty: Math.max(1, Number(item.qty) || 1),
        unitPrice: Number(item.unitPrice) || 0
      }))
      .sort((a, b) => a.pid - b.pid)

    for (const { pid, qty, unitPrice } of orderLines) {
      if (pid) {
        const allocatedQty = await allocateStock(client, pid, qty)
        await client.query(
          `
            INSERT INTO order_details (order_id, product_id, unit_price, quantity, discount, allocated_qty)
            VALUES ($1, $2, $3, $4, $5, $6)
          `,
          [nextOrderId, pid, unitPrice, qty, 0, allocatedQty]
        )
      }
    }

    await client.query('COMMIT')

    const suffix = String(nextOrderId).padStart(8, '0')
    res.status(201).json({
      ok: true,
      data: {
        orderId: nextOrderId,
        orderNo: `NW-${suffix}`,
        status: savedOrder.status || 'PENDING_PAYMENT',
        submittedAt: new Date().toLocaleString('en-US'),
        paidAt: null,
        companyName: String(companyName).trim(),
        taxId: String(taxId).trim(),
        contactName: String(contactName).trim(),
        phone: String(phone).trim(),
        address: String(address).trim(),
        county,
        poNumber: savedOrder.po_number || '',
        requiredDate: requiredDateStr,
        shipVia: inferredShipVia,
        shippingTitle,
        shippingFee: Number(savedOrder.freight ?? shippingFee ?? 0),
        paymentMethodId: savedOrder.payment_method || paymentMethodId,
        paymentTitle,
        virtualAccount: `808-9527-${suffix}`,
        bnplCreditLimit: 'NT$ 300,000 (Instant Approved Limit)',
        gatewayTradeNo: `GW${suffix}88`,
        items,
        totalBoxes: Number(totalBoxes) || items.reduce((s, i) => s + (Number(i.qty) || 0), 0),
        grandTotal: Number(savedOrder.grand_total ?? grandTotal ?? 0)
      }
    })
  } catch (err) {
    await client.query('ROLLBACK')
    console.error('POST /api/orders failed:', err)
    res.status(err.status || 500).json({ ok: false, error: err.message || String(err) })
  } finally {
    client.release()
  }
})

app.get('/api/orders', async (req, res) => {
  try {
    const ordersRes = await pool.query(`
      SELECT
        o.order_id,
        o.customer_id,
        o.order_date,
        o.required_date,
        o.ship_via,
        s.company_name AS shipper_name,
        o.freight,
        o.ship_name,
        o.ship_address,
        o.status,
        o.po_number,
        o.payment_method,
        o.invoice_type,
        o.grand_total
      FROM orders o
      LEFT JOIN shippers s ON s.shipper_id = o.ship_via
      ORDER BY o.order_id DESC
      LIMIT 50
    `)

    const orderRows = ordersRes.rows
    if (orderRows.length === 0) {
      return res.json({ ok: true, data: [] })
    }

    const orderIds = orderRows.map((r) => r.order_id)
    const detailsRes = await pool.query(
      `
        SELECT
          od.order_id,
          od.product_id,
          od.unit_price,
          od.quantity,
          od.discount,
          p.product_name,
          p.sku,
          p.temp_zone,
          p.quantity_per_unit
        FROM order_details od
        LEFT JOIN products p ON od.product_id = p.product_id
        WHERE od.order_id = ANY($1::smallint[])
        ORDER BY od.product_id ASC
      `,
      [orderIds]
    )

    const itemsByOrderId = new Map()
    for (const d of detailsRes.rows) {
      const list = itemsByOrderId.get(d.order_id) || []
      const tempZone = d.temp_zone || 'ambient'
      const tempLabel =
        tempZone === 'chilled'
          ? 'Chilled (0–7°C)'
          : tempZone === 'frozen'
            ? 'Frozen (-18°C)'
            : 'Ambient'

      list.push({
        id: `NW-PRD-${d.product_id}`,
        productId: d.product_id,
        sku: d.sku || `SKU-${String(d.product_id).padStart(5, '0')}`,
        name: d.product_name || `Product #${d.product_id}`,
        spec: d.quantity_per_unit || 'Standard Case',
        tempZone,
        tempLabel,
        unitPrice: Number(d.unit_price ?? 0),
        qty: Number(d.quantity ?? 1)
      })
      itemsByOrderId.set(d.order_id, list)
    }

    const paymentLabelMap = {
      'gateway-card': 'Third-Party Commercial Payment Gateway (Corporate Card / Online Transfer)',
      'virtual-account': 'Corporate Online Banking / ATM Dedicated Virtual Account',
      'b2b-bnpl': 'B2B Buy Now, Pay Later (Instant Credit Check · Net 30)'
    }

    const data = orderRows.map((row) => {
      const suffix = String(row.order_id).padStart(8, '0')
      const items = itemsByOrderId.get(row.order_id) || []
      const totalBoxes = items.reduce((sum, i) => sum + (Number(i.qty) || 0), 0)
      const shipNameStr = row.ship_name || ''
      const parenIdx = shipNameStr.indexOf('(')
      const rawCompany = parenIdx >= 0 ? shipNameStr.slice(0, parenIdx).trim() : shipNameStr.trim()
      const companyName = rawCompany || row.customer_id || 'Northwind Buyer'
      const taxMatch = shipNameStr.match(/\((\d{2,8})/)
      const taxId = taxMatch && taxMatch[1].length === 8 ? taxMatch[1] : '24581930'

      const freightNum = Number(row.freight ?? 0)
      const shippingTitleByShipVia = {
        7: 'Ambient Commercial Freight (HCT Logistics)',
        8: 'Dedicated Express Van (Urgent Route)',
        9: 'Cold-Chain Freight (Chilled 0–7°C / Frozen -18°C)'
      }
      const shippingTitle =
        shippingTitleByShipVia[row.ship_via] ||
        row.shipper_name ||
        (freightNum === 600
          ? 'Dedicated Express Van (Urgent Route)'
          : 'Ambient Commercial Freight (HCT Logistics)')

      const computedSubtotal = items.reduce((s, i) => s + i.unitPrice * i.qty, 0)
      const grandTotal =
        row.grand_total !== null && row.grand_total !== undefined
          ? Number(row.grand_total)
          : Math.round(computedSubtotal * 1.05 + freightNum)

      return {
        orderId: row.order_id,
        orderNo: `NW-${suffix}`,
        status: row.status || 'PENDING_PAYMENT',
        submittedAt: row.order_date
          ? new Date(row.order_date).toLocaleDateString('en-US')
          : '—',
        companyName,
        taxId,
        poNumber: row.po_number || '',
        shippingTitle,
        paymentMethodId: row.payment_method || 'gateway-card',
        paymentTitle: paymentLabelMap[row.payment_method] || row.payment_method || 'Commercial Gateway',
        totalBoxes,
        grandTotal,
        items
      }
    })

    res.json({ ok: true, data })
  } catch (err) {
    console.error('GET /api/orders failed:', err)
    res.status(500).json({ ok: false, error: err.message || String(err) })
  }
})


app.listen(port, () => {
  console.log(`Northwind B2B API running on http://localhost:${port}`)
})