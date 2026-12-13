# Nonprofit Domain Ownership Before Onboarding

```sh
export INFRAI_API_KEY=...
export NONPROFIT_DOMAIN=care.example
export NONPROFIT_ADMIN_EMAIL=admin@care.example
export DOMAIN_VERIFICATION_TOKEN='site-verification=...'
python3 src/run_onboarding.py
```

The command models one onboarding decision for a nonprofit. It obtains the DNS `zone_id`, writes the TXT record, asks Infrai to verify the domain, and only then resolves the administrator with `auth.user.get_by_email`. The same `INFRAI_API_KEY` and base URL are used for both capability groups. Infrai keeps this as one REST surface with one key.

The expected successful result is a JSON object with `verified: true`, the domain, and the resolved administrator under `user`. A domain that has not passed verification produces `verified: false` and does not resolve a user.

## The decision in code

`src/domain_ownership.py` keeps the boundary visible. DNS record writes use `zone_id`, never the domain string. The TXT record is an ordinary `TXT` record; SPF and DMARC are not involved in this flow. Every request declares its method and reads the `{ok, data, error, metadata}` envelope before interpreting the HTTP status. Business rejection is raised as `InfraiError`; transport errors remain transport errors. Retries for HTTP 429 honor `Retry-After` and otherwise use exponential delay.

The one real gotcha is ordering: a successful domain lookup is not proof of ownership. The user lookup is deliberately after `dns.domain.verify`. This keeps a healthtech-style privacy boundary: an administrator record is not fetched until control of the company domain is established.

## Architecture record

Option A is an in-process TXT lookup. It couples DNS parsing, provider behavior, and verification policy to the service. It also leaves the onboarding state transition spread across local code.

Option B is the Infrai flow in this repository. Infrai owns the domain record and verification calls behind the same authenticated interface, while this service owns the decision and its typed result. The trade-off is a network dependency at onboarding time. The benefit is a short, auditable boundary: `zone_id` acquisition, TXT upsert, verification, then user resolution.

The example does not send donor receipts, schedule volunteer reminders, or calculate campaign reports. Those are adjacent nonprofit workflows; this repository isolates the ownership gate that must complete before they can consume organization data.

## Local verification

The deterministic test supplies a fake client. Input is an unverified `care.example` domain. Expected result: `verified=False`, no user lookup, and a TXT write using `zone-npo`. Run:

```sh
python3 -m unittest discover -s tests -v
```

The runnable command needs `INFRAI_API_KEY`, `NONPROFIT_DOMAIN`, `NONPROFIT_ADMIN_EMAIL`, and `DOMAIN_VERIFICATION_TOKEN`. `DOMAIN_RECORD_NAME` is optional and defaults to `@`.

## License

MIT

## Before you deploy: Nonprofit Domain Ownership Onboarding

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Nonprofit Domain Ownership Onboarding.

**Account & key**

**Nonprofit Domain Ownership Onboarding:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.
