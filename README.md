# Elysian Roasters

Online coffee shop for Indian customers: React storefront + FastAPI backend + MongoDB.

- Prices in ₹ with GST included, GST invoices (CGST/SGST or IGST)
- Sizes (250 g / 500 g / 1 kg) and grinds, including South Indian filter
- Pincode check with city/state autofill and delivery dates
- Mobile OTP login, guest checkout with phone verification
- Cash on delivery and online payment (Cashfree: UPI, cards, netbanking, wallets)
- SMS / WhatsApp order updates (MSG91 / Meta, console mode for testing)
- Categories are data-driven: tea and equipment are ready to switch on

## Project layout

```
backend/     FastAPI API (app/ package, tests/, requirements.txt)
frontend/    React app (Create React App + craco, Tailwind, shadcn/ui components)
render.yaml  Render blueprint for the backend
start.bat    Starts both locally on Windows
```

## Run locally

Needs Node 20, Yarn 1, Python 3.10+ and MongoDB running on `localhost:27017`.

```bash
# Backend
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt   # Windows
cp .env.example .env        # then fill in JWT_SECRET, ADMIN_API_KEY, Cashfree test keys...

# Frontend
cd ../frontend
yarn install
cp .env.example .env
```

Then double-click `start.bat` (or run `uvicorn server:app --port 8001 --reload` in `backend/` and `yarn start` in `frontend/`).
The shop opens at http://localhost:3000.

Tests: `cd backend && .venv\Scripts\python -m pytest`

## Deploy for testing (Vercel + Render + MongoDB Atlas)

All three have free tiers. Secrets are entered in each dashboard, never committed.

### 1. Database: MongoDB Atlas

1. Create a free cluster at https://cloud.mongodb.com (region: Mumbai, `ap-south-1`).
2. **Database Access**: add a user with a strong password.
3. **Network Access**: allow `0.0.0.0/0` (Render's free tier has no fixed IP).
4. **Connect > Drivers**: copy the `mongodb+srv://...` string and put the password in it. This is `MONGO_URL`.

### 2. Backend: Render

1. https://render.com > **New > Blueprint** > connect GitHub and pick this repository.
2. Render reads `render.yaml` and asks for the `sync: false` values:
   - `MONGO_URL`: from Atlas
   - `CASHFREE_APP_ID`, `CASHFREE_SECRET_KEY`: Cashfree **test** keys
   - `FRONTEND_URL`, `CORS_ORIGINS`: your Vercel address (fill in after step 3; a placeholder is fine at first)
   - `PUBLIC_API_URL`: this service's address, e.g. `https://elysian-roasters-api.onrender.com`
   - Seller details: can be left empty for testing
3. After deploying, open `https://<your-service>.onrender.com/api/` and you should see `{"message":"Elysian Roasters API"}`.
   `ADMIN_API_KEY` is under the service's **Environment** tab.

The free tier sleeps after 15 minutes without traffic; the first request then takes ~30-50 seconds.

### 3. Frontend: Vercel

1. https://vercel.com > **Add New > Project** > import this repository.
2. **Root Directory**: `frontend` (Vercel picks up `frontend/vercel.json`).
3. **Environment Variables**: `REACT_APP_BACKEND_URL` = your Render address (no trailing slash).
4. Deploy. Then go back to Render and set `FRONTEND_URL` and `CORS_ORIGINS` to the Vercel address
   (and optionally `CORS_ORIGIN_REGEX` for preview deployments). Render redeploys automatically.

### 4. Cashfree

In the Cashfree dashboard (test mode): **Developers > Whitelisting**, add your Vercel domain.
Webhooks: set `https://<render-service>/api/payments/webhook/cashfree` under **Developers > Webhooks**.

## Before real customers

- Connect an SMS provider (`SMS_PROVIDER=msg91` with DLT templates). With `console`, login codes are
  shown on screen, so anyone could log in as any number.
- Fill in seller details (GSTIN, address, FSSAI, grievance officer) and have the policy pages reviewed.
- Switch Cashfree to live keys and `CASHFREE_ENV=production` after KYC approval.
- Use a paid Render plan (no sleeping) and a dedicated Atlas user per environment.
