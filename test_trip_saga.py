import io
import unittest
from contextlib import redirect_stdout

from trip_saga_lab import (
    BookingEvent,
    BookingStep,
    IdempotencyRegistry,
    NonRefundablePivotError,
    TripContext,
    TripEventBus,
    TripSagaOrchestrator,
    book_concert_ticket,
    build_choreographed_trip,
    book_cab,
    book_flight,
    book_hotel,
    cancel_cab,
    cancel_flight,
    cancel_hotel,
    cannot_refund_concert,
)


def make_orchestrator() -> TripSagaOrchestrator:
    steps = [
        BookingStep("book_flight", book_flight, cancel_flight),
        BookingStep("book_hotel", book_hotel, cancel_hotel),
        BookingStep("book_cab", book_cab, cancel_cab),
        BookingStep("book_concert", book_concert_ticket, cannot_refund_concert),
    ]
    return TripSagaOrchestrator(steps, IdempotencyRegistry())


class TripSagaTests(unittest.IsolatedAsyncioTestCase):
    async def test_orchestrator_rolls_back_completed_steps_in_lifo_order(self) -> None:
        ctx = TripContext(fail_cab=True)
        orchestrator = make_orchestrator()
        output = io.StringIO()

        with redirect_stdout(output):
            await orchestrator.execute(ctx)

        self.assertEqual(orchestrator.status, "ROLLED_BACK")
        self.assertIsNone(ctx.flight_ref)
        self.assertIsNone(ctx.hotel_ref)
        self.assertIsNone(ctx.cab_ref)
        self.assertEqual(ctx.failure_reason, "No cabs available at Goa airport")
        self.assertLess(output.getvalue().index("[Hotel] Cancelled"), output.getvalue().index("[Airline] Cancelled"))

    async def test_choreography_compensates_after_cab_failure(self) -> None:
        ctx = TripContext(fail_cab=True)
        bus = TripEventBus(IdempotencyRegistry())
        build_choreographed_trip(bus)

        with redirect_stdout(io.StringIO()):
            await bus.publish(BookingEvent("TripRequested", ctx.correlation_id), ctx)

        self.assertEqual(
            bus.event_log,
            [
                "TripRequested",
                "FlightBooked",
                "HotelBooked",
                "CabBookingFailed",
                "HotelCancelled",
                "FlightCancelled",
            ],
        )
        self.assertIsNone(ctx.flight_ref)
        self.assertIsNone(ctx.hotel_ref)
        self.assertIsNone(ctx.concert_ref)

    async def test_happy_path_completes_after_pivot(self) -> None:
        ctx = TripContext(fail_cab=False)
        orchestrator = make_orchestrator()

        with redirect_stdout(io.StringIO()):
            await orchestrator.execute(ctx)

        self.assertEqual(orchestrator.status, "COMPLETED")
        self.assertIsNotNone(ctx.flight_ref)
        self.assertIsNotNone(ctx.hotel_ref)
        self.assertIsNotNone(ctx.cab_ref)
        self.assertIsNotNone(ctx.concert_ref)

    async def test_repeated_execution_uses_cached_forward_results(self) -> None:
        ctx = TripContext(fail_cab=False)
        orchestrator = make_orchestrator()
        output = io.StringIO()

        with redirect_stdout(output):
            await orchestrator.execute(ctx)
            output.seek(0)
            output.truncate(0)
            await orchestrator.execute(ctx)

        self.assertEqual(orchestrator.status, "COMPLETED")
        self.assertEqual(output.getvalue(), "")
        self.assertIsNotNone(ctx.concert_ref)

    async def test_concert_pivot_cannot_be_compensated(self) -> None:
        ctx = TripContext(fail_cab=False)
        await book_concert_ticket(ctx)

        with self.assertRaises(NonRefundablePivotError):
            await cannot_refund_concert(ctx)


if __name__ == "__main__":
    unittest.main()