CREATE TABLE IF NOT EXISTS public.fertilizer_shops (
    owner_id uuid PRIMARY KEY REFERENCES neon_auth."user"(id) ON DELETE CASCADE,
    store varchar(100) NOT NULL CHECK (length(trim(store)) >= 2),
    phone varchar(10) NOT NULL CHECK (phone ~ '^[6-9][0-9]{9}$'),
    address varchar(200) NOT NULL CHECK (length(trim(address)) >= 3),
    city varchar(80) NOT NULL CHECK (length(trim(city)) >= 2),
    state varchar(80) NOT NULL CHECK (length(trim(state)) >= 2),
    pin varchar(6) NOT NULL CHECK (pin ~ '^[1-9][0-9]{5}$'),
    published boolean NOT NULL DEFAULT false,
    updated_at timestamptz NOT NULL DEFAULT now()
);
