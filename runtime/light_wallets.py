"""Private integration profile for the shared Paperclip runtime."""

PUBLIC_WALLETS = (
    "bitcoincash",
    "dogecoin",
    "dash",
    "decred",
    "firo",
    "namecoin",
    "pivx",
)


def configure_public_wallets(coins):
    # Never change the backend or key space of an existing wallet.
    for name in PUBLIC_WALLETS:
        current = coins.get(name)
        if current is not None and (
            current.get("connection_type") != "light"
            or current.get("manage_daemon")
            or current.get("manage_wallet_daemon")
        ):
            raise ValueError(f"Existing {name} wallet needs a separate migration")
    for name in PUBLIC_WALLETS:
        coins.setdefault(
            name,
            {
                "connection_type": "light",
                "manage_daemon": False,
                "manage_wallet_daemon": False,
                "blocks_confirmed": 6,
            },
        )
