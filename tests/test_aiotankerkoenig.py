"""Test the tankerkoenig API client."""

import asyncio

import aiohttp
from aiointercept import CallbackResult, aiointercept
import pytest
from syrupy import SnapshotAssertion

from aiotankerkoenig import (
    GasType,
    Sort,
    Status,
    Tankerkoenig,
    TankerkoenigConnectionError,
    TankerkoenigConnectionTimeoutError,
    TankerkoenigError,
    TankerkoenigInvalidKeyError,
    TankerkoenigRateLimitError,
)
from tests import load_fixture

TANKERKOENIG_ENDPOINT = "https://creativecommons.tankerkoenig.de"


async def test_unexpected_server_response(
    responses: aiointercept,
    tankerkoenig_client: Tankerkoenig,
) -> None:
    """Test handling unexpected response."""
    responses.get(
        f"{TANKERKOENIG_ENDPOINT}/json/detail.php?apikey=abc123&id=1",
        status=200,
        headers={"Content-Type": "plain/text"},
        body="Yes",
    )
    with pytest.raises(TankerkoenigError):
        await tankerkoenig_client.station_details(station_id="1")


async def test_non_200_response(
    responses: aiointercept,
    tankerkoenig_client: Tankerkoenig,
) -> None:
    """Test handling unexpected response."""
    responses.get(
        f"{TANKERKOENIG_ENDPOINT}/json/detail.php?apikey=abc123&id=1",
        status=500,
        headers={"Content-Type": "plain/text"},
        body="Yes",
    )
    with pytest.raises(TankerkoenigConnectionError):
        await tankerkoenig_client.station_details(station_id="1")


async def test_api_rate_limit(
    responses: aiointercept,
    tankerkoenig_client: Tankerkoenig,
) -> None:
    """Test handling api rate limit response."""
    responses.get(
        f"{TANKERKOENIG_ENDPOINT}/json/detail.php?apikey=abc123&id=1",
        status=503,
        headers={"Content-Type": "plain/text"},
        body="Yes",
    )
    with pytest.raises(TankerkoenigRateLimitError):
        await tankerkoenig_client.station_details(station_id="1")


@pytest.mark.parametrize(
    "message",
    [
        "API-Key existiert nicht",
        "APIKey existiert nicht.",
        "KEY existiert nicht",
        "Key existiert nicht oder ist deaktiviert",  # codespell:ignore
    ],
)
async def test_invalid_apikey_response(
    responses: aiointercept,
    tankerkoenig_client: Tankerkoenig,
    message: str,
) -> None:
    """Test handling of invalid api key response."""
    responses.get(
        f"{TANKERKOENIG_ENDPOINT}/json/detail.php?apikey=abc123&id=1",
        status=200,
        body='{"status": "error", "ok": false, "message": "' + message + '"}',
    )
    with pytest.raises(TankerkoenigInvalidKeyError):
        await tankerkoenig_client.station_details(station_id="1")


@pytest.mark.parametrize("message", ["Idk what happened!", "The monkey is nearby."])
async def test_general_error_response(
    responses: aiointercept,
    tankerkoenig_client: Tankerkoenig,
    message: str,
) -> None:
    """Test handling of a general error response."""
    responses.get(
        f"{TANKERKOENIG_ENDPOINT}/json/detail.php?apikey=abc123&id=1",
        status=200,
        body='{"status": "error", "ok": false, "message": "' + message + '"}',
    )
    with pytest.raises(TankerkoenigError) as exc_info:
        await tankerkoenig_client.station_details(station_id="1")
    assert exc_info.type is TankerkoenigError


async def test_putting_in_own_session(
    responses: aiointercept,
) -> None:
    """Test putting in own session."""
    responses.get(
        f"{TANKERKOENIG_ENDPOINT}/json/detail.php?apikey=abc123&id=1",
        status=200,
        body=load_fixture("detail.json"),
    )
    async with aiohttp.ClientSession() as session:
        tankerkoenig = Tankerkoenig(api_key="abc123", session=session)
        await tankerkoenig.station_details(station_id="1")
        assert tankerkoenig.session is not None
        assert not tankerkoenig.session.closed
        await tankerkoenig.close()
        assert not tankerkoenig.session.closed


async def test_creating_own_session(
    responses: aiointercept,
) -> None:
    """Test creating own session."""
    responses.get(
        f"{TANKERKOENIG_ENDPOINT}/json/detail.php?apikey=abc123&id=1",
        status=200,
        body=load_fixture("detail.json"),
    )
    tankerkoenig = Tankerkoenig(api_key="abc123")
    await tankerkoenig.station_details(station_id="1")
    assert tankerkoenig.session is not None
    assert not tankerkoenig.session.closed
    await tankerkoenig.close()
    assert tankerkoenig.session.closed


async def test_station_details(
    responses: aiointercept,
    tankerkoenig_client: Tankerkoenig,
    snapshot: SnapshotAssertion,
) -> None:
    """Test retrieving station details."""
    responses.get(
        f"{TANKERKOENIG_ENDPOINT}/json/detail.php?apikey=abc123&id=1",
        status=200,
        body=load_fixture("detail.json"),
    )
    assert await tankerkoenig_client.station_details(station_id="1") == snapshot


async def test_nearby_stations(
    responses: aiointercept,
    tankerkoenig_client: Tankerkoenig,
    snapshot: SnapshotAssertion,
) -> None:
    """Test retrieving nearby stations."""
    responses.get(
        f"{TANKERKOENIG_ENDPOINT}/json/list.php?apikey=abc123&lat=53.1&lng=7.8&rad=5&sort=dist&type=all",
        status=200,
        body=load_fixture("list.json"),
    )
    assert (
        await tankerkoenig_client.nearby_stations(
            coordinates=(53.1, 7.8),
            radius=5,
            gas_type=GasType.ALL,
            sort=Sort.DISTANCE,
        )
        == snapshot
    )


async def test_prices(
    responses: aiointercept,
    tankerkoenig_client: Tankerkoenig,
    snapshot: SnapshotAssertion,
) -> None:
    """Test retrieving nearby stations."""
    responses.get(
        f"{TANKERKOENIG_ENDPOINT}/json/prices.php?apikey=abc123&ids=4fd02fd5-0a4c-46b3-a9b9-a488a62454be",
        status=200,
        body=load_fixture("prices.json"),
    )
    assert (
        await tankerkoenig_client.prices(
            station_ids=["4fd02fd5-0a4c-46b3-a9b9-a488a62454be"],
        )
        == snapshot
    )


async def test_prices_unavailable(
    responses: aiointercept,
    tankerkoenig_client: Tankerkoenig,
) -> None:
    """Test prices for stations without a fuel type or without any prices."""
    responses.get(
        f"{TANKERKOENIG_ENDPOINT}/json/prices.php?apikey=abc123&ids=60c0eefa-d2a8-4f5c-82cc-b5244ecae955,446bdcf5-9f75-47fc-9cfa-2c3d6fda1c3b,44444444-4444-4444-4444-444444444444",
        status=200,
        body=load_fixture("prices_unavailable.json"),
    )
    prices = await tankerkoenig_client.prices(
        station_ids=[
            "60c0eefa-d2a8-4f5c-82cc-b5244ecae955",
            "446bdcf5-9f75-47fc-9cfa-2c3d6fda1c3b",
            "44444444-4444-4444-4444-444444444444",
        ],
    )

    diesel_only = prices["60c0eefa-d2a8-4f5c-82cc-b5244ecae955"]
    assert diesel_only.status is Status.OPEN
    assert diesel_only.e5 is None
    assert diesel_only.e10 is None
    assert diesel_only.diesel == 1.189

    assert prices["446bdcf5-9f75-47fc-9cfa-2c3d6fda1c3b"].status is Status.CLOSED

    no_prices = prices["44444444-4444-4444-4444-444444444444"]
    assert no_prices.status is Status.NO_PRICES
    assert no_prices.e5 is None
    assert no_prices.e10 is None
    assert no_prices.diesel is None


async def test_timeout(
    responses: aiointercept,
) -> None:
    """Test request timeout."""

    async def delayed_response(
        *_args: object,
        **_kwargs: object,
    ) -> CallbackResult:
        await asyncio.sleep(0.1)
        return CallbackResult()

    responses.get(
        f"{TANKERKOENIG_ENDPOINT}/json/detail.php?apikey=abc123&id=1",
        callback=delayed_response,
    )
    async with (
        aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=0.01),
        ) as session,
        Tankerkoenig(
            api_key="abc123",
            session=session,
        ) as tankerkoenig_client,
    ):
        with pytest.raises(TankerkoenigConnectionTimeoutError):
            await tankerkoenig_client.station_details(station_id="1")


async def test_timeout_cancellation() -> None:
    """Test request timeout raised as a cancelled task."""

    class TimeoutSession:
        """Session raising a timeout cancellation from get."""

        def get(
            self,
            *_args: object,
            **_kwargs: object,
        ) -> "TimeoutSession":
            """Return self as an async context manager."""
            return self

        async def __aenter__(self) -> None:
            """Raise cancellation with a timeout reason."""
            msg = "Global task timeout"
            raise asyncio.CancelledError(msg)

        async def __aexit__(self, *_exc_info: object) -> None:
            """Async exit."""

    tankerkoenig_client = Tankerkoenig(
        api_key="abc123",
        session=TimeoutSession(),  # type: ignore[arg-type]
    )
    with pytest.raises(TankerkoenigConnectionTimeoutError):
        await tankerkoenig_client.station_details(station_id="1")


async def test_non_timeout_cancellation() -> None:
    """Test request cancellation without timeout reason."""

    class CancelledSession:
        """Session raising a non-timeout cancellation from get."""

        def get(
            self,
            *_args: object,
            **_kwargs: object,
        ) -> "CancelledSession":
            """Return self as an async context manager."""
            return self

        async def __aenter__(self) -> None:
            """Raise cancellation without a timeout reason."""
            raise asyncio.CancelledError

        async def __aexit__(self, *_exc_info: object) -> None:
            """Async exit."""

    tankerkoenig_client = Tankerkoenig(
        api_key="abc123",
        session=CancelledSession(),  # type: ignore[arg-type]
    )
    with pytest.raises(asyncio.CancelledError):
        await tankerkoenig_client.station_details(station_id="1")
