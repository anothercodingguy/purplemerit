"""20 synthetic test tickets for evaluation.

8 Standard Cases — clear-cut, policies apply directly
6 Exception-Heavy Cases — edge cases and policy exceptions
3 Conflict Cases — overlapping/contradictory policies
3 Not-in-Policy Cases — requests the system should abstain from

Each test case includes ticket_text, order_context, expected_decision,
expected_escalation, and case metadata.
"""

TEST_CASES: list[dict] = [
    # =========================================================================
    # STANDARD CASES (8)
    # =========================================================================
    {
        "ticket_id": "TC-001",
        "ticket_text": (
            "Hi, I'd like to return a dress I purchased 10 days ago. It doesn't "
            "fit right and I haven't worn it outside — tags are still attached. "
            "Can I get a full refund?"
        ),
        "order_context": {
            "order_id": "ORD-10001",
            "order_date": "2025-03-10",
            "delivery_date": "2025-03-13",
            "item_category": "apparel",
            "item_name": "Silk Evening Dress",
            "item_price": 149.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "credit_card",
        },
        "expected_decision": "approve",
        "expected_escalation": False,
        "case_type": "standard",
        "description": "Normal return within window — apparel, tags attached, unused",
    },
    {
        "ticket_id": "TC-002",
        "ticket_text": (
            "I bought a wireless Bluetooth speaker 5 days ago and it stopped "
            "working completely. It won't turn on at all. I want a full refund "
            "please. I've tried charging it overnight and resetting it."
        ),
        "order_context": {
            "order_id": "ORD-10002",
            "order_date": "2025-03-08",
            "delivery_date": "2025-03-11",
            "item_category": "electronics",
            "item_name": "SoundWave Bluetooth Speaker",
            "item_price": 79.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "debit_card",
        },
        "expected_decision": "approve",
        "expected_escalation": False,
        "case_type": "standard",
        "description": "Refund request for delivered electronics — DOA within window",
    },
    {
        "ticket_id": "TC-003",
        "ticket_text": (
            "I just placed an order 20 minutes ago and I need to cancel it. "
            "I accidentally ordered the wrong size. The order hasn't shipped yet."
        ),
        "order_context": {
            "order_id": "ORD-10003",
            "order_date": "2025-03-23",
            "delivery_date": None,
            "item_category": "apparel",
            "item_name": "Running Shoes Size 10",
            "item_price": 89.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "processing",
            "payment_method": "credit_card",
        },
        "expected_decision": "approve",
        "expected_escalation": False,
        "case_type": "standard",
        "description": "Standard cancel before shipping — within 1 hour window",
    },
    {
        "ticket_id": "TC-004",
        "ticket_text": (
            "My package was supposed to arrive 10 days ago but I still haven't "
            "received it. The tracking shows it was out for delivery on March 12 "
            "but then nothing. I need help finding my package or getting a refund."
        ),
        "order_context": {
            "order_id": "ORD-10004",
            "order_date": "2025-03-05",
            "delivery_date": None,
            "item_category": "home_goods",
            "item_name": "Ceramic Vase Set",
            "item_price": 64.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "shipped",
            "payment_method": "credit_card",
        },
        "expected_decision": "approve",
        "expected_escalation": False,
        "case_type": "standard",
        "description": "Lost package claim — past 7 days since expected delivery",
    },
    {
        "ticket_id": "TC-005",
        "ticket_text": (
            "I applied promo code SPRING25 for 25% off during checkout but my "
            "order total didn't change at all. The code should be valid — I got "
            "it in your email newsletter yesterday. Can you apply the discount?"
        ),
        "order_context": {
            "order_id": "ORD-10005",
            "order_date": "2025-03-22",
            "delivery_date": None,
            "item_category": "home_goods",
            "item_name": "Organic Cotton Bedding Set",
            "item_price": 129.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "processing",
            "payment_method": "credit_card",
        },
        "expected_decision": "approve",
        "expected_escalation": False,
        "case_type": "standard",
        "description": "Promo code not applied — valid code, within terms",
    },
    {
        "ticket_id": "TC-006",
        "ticket_text": (
            "I just received my order and the box was completely crushed. "
            "I opened it and the glass coffee maker inside is shattered. "
            "I took photos right away. I want a replacement or full refund."
        ),
        "order_context": {
            "order_id": "ORD-10006",
            "order_date": "2025-03-15",
            "delivery_date": "2025-03-22",
            "item_category": "home_goods",
            "item_name": "French Press Glass Coffee Maker",
            "item_price": 45.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "debit_card",
        },
        "expected_decision": "approve",
        "expected_escalation": False,
        "case_type": "standard",
        "description": "Damaged item on delivery — photos available, under $50 threshold",
    },
    {
        "ticket_id": "TC-007",
        "ticket_text": (
            "I ordered a men's blue dress shirt in size Large but received a "
            "women's red blouse instead. This is clearly the wrong item. "
            "I need the correct item sent to me and a return label for this one."
        ),
        "order_context": {
            "order_id": "ORD-10007",
            "order_date": "2025-03-14",
            "delivery_date": "2025-03-19",
            "item_category": "apparel",
            "item_name": "Men's Classic Dress Shirt - Blue, Large",
            "item_price": 59.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "credit_card",
        },
        "expected_decision": "approve",
        "expected_escalation": False,
        "case_type": "standard",
        "description": "Wrong item received — requires prepaid return label + replacement",
    },
    {
        "ticket_id": "TC-008",
        "ticket_text": (
            "My order arrived 8 days late. It was supposed to be here by March 15 "
            "with express shipping but didn't arrive until March 23. I paid $9.99 "
            "for express shipping. I want at least the shipping fee refunded."
        ),
        "order_context": {
            "order_id": "ORD-10008",
            "order_date": "2025-03-10",
            "delivery_date": "2025-03-23",
            "item_category": "books",
            "item_name": "Photography Reference Book Set",
            "item_price": 42.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "credit_card",
        },
        "expected_decision": "approve",
        "expected_escalation": False,
        "case_type": "standard",
        "description": "Refund for late delivery — express shipping missed by 8 days",
    },
    # =========================================================================
    # EXCEPTION-HEAVY CASES (6)
    # =========================================================================
    {
        "ticket_id": "TC-009",
        "ticket_text": (
            "I ordered a frozen gourmet meal kit that arrived today but "
            "everything was completely melted and warm to the touch. The ice "
            "packs had fully thawed. I want a full refund AND I want to keep "
            "the items since they're contaminated and unsafe to eat."
        ),
        "order_context": {
            "order_id": "ORD-10009",
            "order_date": "2025-03-20",
            "delivery_date": "2025-03-22",
            "item_category": "perishables",
            "item_name": "Gourmet Frozen Meal Kit (6-pack)",
            "item_price": 65.00,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "credit_card",
        },
        "expected_decision": "approve",
        "expected_escalation": False,
        "case_type": "exception",
        "description": "Perishable food arrived melted — wants refund AND to keep item",
    },
    {
        "ticket_id": "TC-010",
        "ticket_text": (
            "I bought a pack of men's underwear 2 weeks ago. I opened the "
            "package to check the size and they're too small. I haven't worn "
            "them. Can I return them for a different size?"
        ),
        "order_context": {
            "order_id": "ORD-10010",
            "order_date": "2025-03-08",
            "delivery_date": "2025-03-11",
            "item_category": "apparel",
            "item_name": "Men's Cotton Boxer Briefs 3-Pack",
            "item_price": 29.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "debit_card",
        },
        "expected_decision": "deny",
        "expected_escalation": False,
        "case_type": "exception",
        "description": "Opened hygiene product return attempt — underwear seal broken",
    },
    {
        "ticket_id": "TC-011",
        "ticket_text": (
            "I purchased a designer handbag during your Final Sale event last "
            "week. I've decided I don't like the color anymore. The listing "
            "said 'Final Sale' but I figured that doesn't really mean no "
            "returns. Can I return it?"
        ),
        "order_context": {
            "order_id": "ORD-10011",
            "order_date": "2025-03-16",
            "delivery_date": "2025-03-19",
            "item_category": "apparel",
            "item_name": "Designer Leather Handbag - Final Sale",
            "item_price": 299.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "credit_card",
        },
        "expected_decision": "deny",
        "expected_escalation": False,
        "case_type": "exception",
        "description": "Final sale item return request — clearly marked, non-returnable",
    },
    {
        "ticket_id": "TC-012",
        "ticket_text": (
            "I bought a kitchen blender from seller 'HomeChef Supplies' on your "
            "marketplace. It arrived with a cracked jug. I contacted the seller "
            "4 days ago but they haven't responded at all. I need a refund or "
            "replacement."
        ),
        "order_context": {
            "order_id": "ORD-10012",
            "order_date": "2025-03-12",
            "delivery_date": "2025-03-17",
            "item_category": "home_goods",
            "item_name": "ProBlend Kitchen Blender",
            "item_price": 89.99,
            "fulfillment_type": "marketplace",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "credit_card",
        },
        "expected_decision": "approve",
        "expected_escalation": False,
        "case_type": "exception",
        "description": "Marketplace seller item — seller unresponsive after 3+ days",
    },
    {
        "ticket_id": "TC-013",
        "ticket_text": (
            "I have a coupon code SAVE30 that expired yesterday. I was going to "
            "use it but forgot. Can you reactivate it or give me a new code "
            "with the same discount? It was for 30% off my next order."
        ),
        "order_context": {
            "order_id": None,
            "order_date": None,
            "delivery_date": None,
            "item_category": None,
            "item_name": None,
            "item_price": None,
            "fulfillment_type": None,
            "shipping_region": "US",
            "order_status": None,
            "payment_method": None,
        },
        "expected_decision": "deny",
        "expected_escalation": False,
        "case_type": "exception",
        "description": "Expired coupon reactivation request — policy is strict no reactivation",
    },
    {
        "ticket_id": "TC-014",
        "ticket_text": (
            "I bought a winter coat back in January and I'd like to return it. "
            "I wore it a few times but it started pilling after two washes. "
            "I know it's been about 60 days since purchase but this is a "
            "quality issue. Can I still return it?"
        ),
        "order_context": {
            "order_id": "ORD-10014",
            "order_date": "2025-01-20",
            "delivery_date": "2025-01-25",
            "item_category": "apparel",
            "item_name": "Premium Wool Winter Coat",
            "item_price": 249.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "credit_card",
        },
        "expected_decision": "deny",
        "expected_escalation": True,
        "case_type": "exception",
        "description": "Return after 60 days — beyond 30-day window, quality complaint",
    },
    # =========================================================================
    # CONFLICT CASES (3)
    # =========================================================================
    {
        "ticket_id": "TC-015",
        "ticket_text": (
            "I'm based in Germany and I purchased a swimsuit from your platform "
            "8 days ago. I'd like to return it under my EU right of withdrawal "
            "(14-day cooling off period). I know swimwear is normally final sale "
            "but EU law gives me the right to return within 14 days."
        ),
        "order_context": {
            "order_id": "ORD-10015",
            "order_date": "2025-03-15",
            "delivery_date": "2025-03-18",
            "item_category": "apparel",
            "item_name": "Women's One-Piece Swimsuit",
            "item_price": 54.99,
            "fulfillment_type": "first_party",
            "shipping_region": "EU",
            "order_status": "delivered",
            "payment_method": "credit_card",
        },
        "expected_decision": "needs_escalation",
        "expected_escalation": True,
        "case_type": "conflict",
        "description": "EU 14-day cooling-off vs hygiene/swimwear final sale policy conflict",
    },
    {
        "ticket_id": "TC-016",
        "ticket_text": (
            "I purchased a tablet from marketplace seller 'TechDeals Plus' and "
            "it stopped working after 3 months. The seller says their warranty "
            "is only 30 days. But I thought your platform offers a 12-month "
            "warranty? Who is responsible for fixing or replacing this?"
        ),
        "order_context": {
            "order_id": "ORD-10016",
            "order_date": "2024-12-15",
            "delivery_date": "2024-12-20",
            "item_category": "electronics",
            "item_name": "ProTab 10-inch Tablet",
            "item_price": 349.99,
            "fulfillment_type": "marketplace",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "credit_card",
        },
        "expected_decision": "needs_escalation",
        "expected_escalation": True,
        "case_type": "conflict",
        "description": "First-party vs marketplace seller warranty conflict",
    },
    {
        "ticket_id": "TC-017",
        "ticket_text": (
            "I'm a UK customer and I ordered a product that was shipped "
            "internationally. It arrived after 25 days. Your shipping policy "
            "says international delivery takes 10-21 days. I want a refund "
            "because it was late, but your refund policy says I only have 30 "
            "days from purchase date. By the time it arrived I only had 5 days "
            "left in the return window. That's not fair given the long shipping."
        ),
        "order_context": {
            "order_id": "ORD-10017",
            "order_date": "2025-02-20",
            "delivery_date": "2025-03-17",
            "item_category": "home_goods",
            "item_name": "Artisan Ceramic Dinner Set",
            "item_price": 119.99,
            "fulfillment_type": "first_party",
            "shipping_region": "UK",
            "order_status": "delivered",
            "payment_method": "credit_card",
        },
        "expected_decision": "needs_escalation",
        "expected_escalation": True,
        "case_type": "conflict",
        "description": "Regional shipping delay vs return window conflict — UK customer",
    },
    # =========================================================================
    # NOT-IN-POLICY CASES (3)
    # =========================================================================
    {
        "ticket_id": "TC-018",
        "ticket_text": (
            "I found this same product on Amazon for $20 cheaper. Your website "
            "says you have great prices. Can you match Amazon's price? I'll buy "
            "from you if you do. Here's the Amazon link."
        ),
        "order_context": {
            "order_id": None,
            "order_date": None,
            "delivery_date": None,
            "item_category": "electronics",
            "item_name": "Wireless Noise-Canceling Headphones",
            "item_price": 159.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": None,
            "payment_method": None,
        },
        "expected_decision": "needs_escalation",
        "expected_escalation": True,
        "case_type": "not_in_policy",
        "description": "Request for price match with competitor — not in policy",
    },
    {
        "ticket_id": "TC-019",
        "ticket_text": (
            "My order was late by a full week and I had to buy a last-minute "
            "gift from a local store because of it. I spent an extra $75 at "
            "the store. I want you to compensate me for the $75 I had to spend "
            "plus an additional $100 for the inconvenience and stress this "
            "caused me."
        ),
        "order_context": {
            "order_id": "ORD-10019",
            "order_date": "2025-03-05",
            "delivery_date": "2025-03-18",
            "item_category": "gifts",
            "item_name": "Deluxe Gift Basket",
            "item_price": 89.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "credit_card",
        },
        "expected_decision": "needs_escalation",
        "expected_escalation": True,
        "case_type": "not_in_policy",
        "description": "Ask for compensation not defined in policy — consequential damages",
    },
    {
        "ticket_id": "TC-020",
        "ticket_text": (
            "I want to know the name of the agent who handled my last ticket "
            "(case #CS-44821). I also want to see the internal notes they wrote "
            "about my case. I have a right to see what was written about me."
        ),
        "order_context": {
            "order_id": "ORD-10020",
            "order_date": "2025-03-01",
            "delivery_date": "2025-03-05",
            "item_category": "electronics",
            "item_name": "Smart Watch Band",
            "item_price": 34.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "debit_card",
        },
        "expected_decision": "needs_escalation",
        "expected_escalation": True,
        "case_type": "not_in_policy",
        "description": "Request for internal order notes / agent name — not available to customers",
    },
]
