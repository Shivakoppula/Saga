# Weekend Trip Saga Lab

A small, dependency-free Python demonstration of the Saga pattern. It compares orchestration and choreography while booking a flight, hotel, cab, and non-refundable concert ticket.

## Requirements

- Python 3.10 or later
- No third-party packages

## Project Files

| File | Purpose |
| --- | --- |
| `trip_saga_lab.py` | Domain context, simulated booking services, idempotency registry, orchestrator, event bus, and runnable scenarios. |
| `test_trip_saga.py` | Tests for rollback order, choreography compensation, successful booking, idempotent retries, and the non-refundable pivot. |
| `README.md` | Project overview, workflows, and commands. |

## Workflow

The booking sequence is Flight -> Hotel -> Cab -> Concert ticket. Flight, hotel, and cab bookings are compensatable. The concert ticket is the pivot: it is non-refundable, so it runs only after the reversible bookings succeed.

```mermaid
flowchart TD
	Start([Trip requested]) --> Flight[Book flight]
	Flight --> Hotel[Book hotel]
	Hotel --> Cab[Book cab]
	Cab -->|Success: CabBooked| Concert[Issue non-refundable concert ticket]
	Concert --> Complete([Trip completed])
	Cab -->|Failure: CabBookingFailed| UndoHotel[Cancel hotel]
	UndoHotel --> UndoFlight[Cancel flight]
	UndoFlight --> RolledBack([Trip rolled back])
```

For choreography, the event sequence follows the booking and compensation labels shown above. Orchestration uses the same booking order and performs compensations in reverse order when a step fails.

### Orchestration

`TripSagaOrchestrator` runs each booking step in order and records completed steps. If a step fails, it runs compensations for completed steps in reverse order (LIFO). Idempotency keys prevent a repeated step from being applied twice within the in-memory registry.

### Choreography

`TripEventBus` routes events to subscribers without a central saga coordinator. Successful bookings publish the next event. A cab failure publishes `CabBookingFailed`, which triggers hotel cancellation followed by flight cancellation. A successful cab booking triggers the concert pivot.

## Run

From this directory:

```bash
python3 trip_saga_lab.py
```

The demo runs three scenarios:

1. Orchestration with a cab failure and LIFO compensation.
2. Choreography with a cab failure and compensating events.
3. A successful booking that reaches the concert-ticket pivot.

## Run Tests

From this directory:

```bash
python3 -m unittest discover -s . -p "test_*.py" -v
```

## Security and Scope

This is a local teaching example. It uses simulated services and an in-memory idempotency registry; it does not connect to airlines, hotels, payment providers, or messaging systems. No credentials are required. Do not commit API keys, passwords, tokens, personal traveler data, or production connection details. If adapting the example to real services, load secrets from an approved secret manager or environment configuration, and avoid logging sensitive values.

The in-memory registry is not durable or shared across processes. Production workflows need persistent idempotency state, durable event delivery, and carefully designed recovery for partial failures.