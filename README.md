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

## Workflows

Both examples use the same transaction order: Flight -> Hotel -> Cab -> Concert ticket. Flight, hotel, and cab bookings are compensatable. The concert ticket is the non-refundable pivot and runs only after all reversible bookings succeed. A Saga handles failures with compensating transactions rather than a shared database rollback.

### Orchestration Workflow

`TripSagaOrchestrator` is the central coordinator. It runs each booking step sequentially, records completed steps, and, on failure, compensates completed steps in LIFO order. The failed step itself is not compensated. For example, a cab failure triggers hotel cancellation followed by flight cancellation. If a step fails before the concert ticket is issued, completed reversible steps can be compensated. Once the ticket is issued, it cannot be undone; any later work in an extended Saga should be retryable and idempotent.

```mermaid
flowchart TD
	Start([Trip requested]) --> Coordinator[TripSagaOrchestrator]
	Coordinator --> Flight[Book flight]
	Flight --> Hotel[Book hotel]
	Hotel --> Cab[Book cab]
	Cab -->|Success| Concert[Issue non-refundable concert ticket]
	Concert --> Complete([Trip completed])
	Flight -->|Failure| Fail[Stop forward steps]
	Hotel -->|Failure| Fail
	Cab -->|Failure| Fail
	Concert -->|Failure before ticket issuance| Fail
	Fail --> Stack[Compensate completed steps in reverse order]
	Stack --> RolledBack([Trip rolled back])
```

The diagram shows the general orchestration policy: the coordinator uses its completed-step list to choose compensations. In the runnable cab-failure scenario, the actual order is cancel hotel, then cancel flight.

### Choreography Workflow

`TripEventBus` has no central saga coordinator. Each subscriber performs a service action and publishes the event that activates the next subscriber. The current implementation demonstrates the happy path and cab-failure compensation:

```mermaid
flowchart TD
	Start([TripRequested]) --> Flight[Book flight]
	Flight --> FlightEvent([FlightBooked])
	FlightEvent --> Hotel[Book hotel]
	Hotel --> HotelEvent([HotelBooked])
	HotelEvent --> Cab[Book cab]
	Cab -->|Success| CabEvent([CabBooked])
	CabEvent --> Concert[Issue non-refundable ticket]
	Concert --> Done([ConcertBooked])
	Cab -->|Failure| CabFailed([CabBookingFailed])
	CabFailed --> CancelHotel[Cancel hotel]
	CancelHotel --> HotelCancelled([HotelCancelled])
	HotelCancelled --> CancelFlight[Cancel flight]
	CancelFlight --> FlightCancelled([FlightCancelled])
```

The choreography code catches cab-booking errors and publishes `CabBookingFailed`; subscribers then cancel the hotel and flight. It does not currently define compensation handlers for flight or hotel failures, or recovery for a concert-service failure.

### Pattern Differences

| Concern | Orchestration | Choreography |
| --- | --- | --- |
| Workflow control | One `TripSagaOrchestrator` decides and invokes each next step. | Each event subscriber performs its action and publishes the next event. |
| Failure handling | The coordinator catches a step failure and walks completed steps backward. | A failure event must have subscribers that publish compensating events. |
| Visibility | Step order and rollback stack are visible in one coordinator. | The flow is distributed across event handlers; the event log shows the path. |
| Current demo coverage | Cab failure rolls back completed steps; a separate scenario demonstrates full success. | Cab failure triggers hotel and flight cancellation; a separate path reaches the pivot on success. |
| Main trade-off | Easier to see and control centrally, but coordinator owns the workflow. | Loosely coupled services, but event chains and recovery paths are spread across subscribers. |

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

## Commit Workflow

Configure the Git author for this repository before committing. These settings are local to this repository and do not change your global Git identity. To use the requested author name for every commit in this repository:

```bash
git config user.name "shivakoppula"
git config user.email "your-verified-email-or-GitHub-noreply-address"
```

Replace the email placeholder in your terminal with an address you control, or your Git hosting provider's verified noreply address. Do not put passwords, access tokens, or other credentials in Git configuration or commits. Check the configured name with `git config user.name` before committing.

Then stage and commit your changes:

```bash
git add README.md trip_saga_lab.py test_trip_saga.py
git commit -m "Document saga workflow"
```

## Security and Scope

This is a local teaching example. It uses simulated services and an in-memory idempotency registry; it does not connect to airlines, hotels, payment providers, or messaging systems. No credentials are required. Do not commit API keys, passwords, tokens, personal traveler data, or production connection details. If adapting the example to real services, load secrets from an approved secret manager or environment configuration, and avoid logging sensitive values.

The in-memory registry is not durable or shared across processes. Production workflows need persistent idempotency state, durable event delivery, and carefully designed recovery for partial failures.