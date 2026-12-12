import express from 'express'
import cors from 'cors'
import dotenv from 'dotenv'
import { pool } from './db.js'

dotenv.config()

const app = express()
const port = process.env.PORT || 3001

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
        p.temp_zone
      FROM products p
      LEFT JOIN categories c ON p.category_id = c.category_id
      ORDER BY p.product_id ASC
    `
    const result = await pool.query(sql)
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
      spec: row.quantity_per_unit || 'Standard Case',
      discontinued: Boolean(row.discontinued)
    }))

    res.json({ ok: true, data: products })
  } catch (err) {
    console.error('GET /api/products failed:', err)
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
      poNumber = '',
      shippingTitle = '',
      shippingFee = 0,
      paymentMethodId = 'gateway-card',
      paymentTitle = '',
      invoiceType = 'triplicate',
      items = [],
      totalBoxes = 0,
      grandTotal = 0
    } = req.body || {}

    if (!companyName || !taxId || !contactName || !phone || !address) {
      return res.status(400).json({ ok: false, error: 'Missing required buyer or delivery fields.' })
    }
    if (!/^\d{8}$/.test(String(taxId).trim())) {
      return res.status(400).json({ ok: false, error: 'Tax ID must be an 8-digit number.' })
    }
    if (!Array.isArray(items) || items.length === 0) {
      return res.status(400).json({ ok: false, error: 'Order items cannot be empty.' })
    }

    await client.query('BEGIN')

    // 若 order_id 非自動遞增，改用 MAX(order_id) + 1 避免主鍵衝突
    const maxIdRes = await client.query('SELECT COALESCE(MAX(order_id), 10248)::int AS max_id FROM orders')
    const nextOrderId = Number(maxIdRes.rows[0]?.max_id || 10248) + 1

    // 若 orders.customer_id 有外鍵約束，先取一筆既有 customer_id 作 fallback
    const custRes = await client.query('SELECT customer_id FROM customers LIMIT 1')
    const fallbackCustomerId = custRes.rows[0]?.customer_id || null

    const todayStr = new Date().toISOString().slice(0, 10)
    const shipName = `${String(companyName).trim()} (${String(taxId).trim()}) - ${String(contactName).trim()}`.slice(0, 40)
    const shipAddress = `${String(address).trim()} [${String(phone).trim()}]`.slice(0, 60)
    const insertOrderSql = `
      INSERT INTO orders (
        order_id,
        customer_id,
        order_date,
        freight,
        ship_name,
        ship_address,
        status,
        po_number,
        payment_method,
        invoice_type,
        grand_total
      )
      VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
      RETURNING *
    `

    const orderResult = await client.query(insertOrderSql, [
      nextOrderId,
      fallbackCustomerId,
      todayStr,
      Number(shippingFee) || 0,
      shipName,
      shipAddress,
      'PENDING_PAYMENT',
      String(poNumber).trim() || null,
      paymentMethodId,
      invoiceType,
      Number(grandTotal) || 0
    ])

    const savedOrder = orderResult.rows[0]

    for (const item of items) {
      const pid = Number(item.productId ?? String(item.id || '').replace('NW-PRD-', ''))
      const qty = Math.max(1, Number(item.qty) || 1)
      const unitPrice = Number(item.unitPrice) || 0

      if (pid) {
        await client.query(
          `
            INSERT INTO order_details (order_id, product_id, unit_price, quantity, discount)
            VALUES ($1, $2, $3, $4, $5)
          `,
          [nextOrderId, pid, unitPrice, qty, 0]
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
        poNumber: savedOrder.po_number || '',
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
    res.status(500).json({ ok: false, error: err.message || String(err) })
  } finally {
    client.release()
  }
})

app.listen(port, () => {
  console.log(`Northwind B2B API running on http://localhost:${port}`)
})