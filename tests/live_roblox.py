"""Opt-in public API check. No Sober launch, account access or server joins."""

from soberpro.roblox import Client, join_url


def main():
    client = Client()
    results = client.discover("Murder Mystery 2")
    game = client.discover("https://www.roblox.com/games/142823291/Murder-Mystery-2")[0]
    assert game.universe == 66654135 and any(g.place == game.place for g in results)
    icons = client.icons(results)
    assert client.image(icons[game.universe])
    first, cursor = client.servers(game.place)
    assert first and cursor
    second, _ = client.servers(game.place, cursor=cursor)
    descending, _ = client.servers(game.place, True)
    assert second and descending
    assert join_url(game.place, first[0].job).endswith("&gameInstanceId=" + first[0].job)
    print(
        f"Results {len(results)}, icons {len(icons)}, server pages "
        f"{len(first)}, {len(second)}, descending {len(descending)}"
    )


if __name__ == "__main__":
    main()
