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
      spec: row.quantity_per_unit || '標準箱規',
      discontinued: Boolean(row.discontinued)
    }))

    res.json({ ok: true, data: products })
  } catch (err) {
    console.error('GET /api/products failed:', err)
    res.status(500).json({ ok: false, error: err.message || String(err) })
  }
})

app.listen(port, () => {
  console.log(`Northwind B2B API running on http://localhost:${port}`)
})