# Reaching a goal

The Market tab says where a plan ends. This page is about the question the other way round: you name the net amount
you want, and the Planner looks for what in the plan would bring you there.

## What it answers

*"I want ₪400,000 in ten years, after tax. How much do I have to put in? What return would do it with what I already
put in? And when would I first be there?"*

Four answers, each changing one thing and leaving the rest of the plan as typed:
- **the recurring deposits** that end at the goal, with the one-off sums as they are;
- **the one-off deposit** that ends at it, with the recurring ones as they are (with no one-off sum typed: one on the
  plan's first day);
- **the constant yearly return** at which the deposits as typed end at it;
- **the first day** a sale would have given it.

The goal is a net value: after the fees, the commissions and the tax of selling everything, in shekels of the first
deposit's day. A plan that keeps cash aside (Buy the dip) counts that cash.

## Formula

### The deposits

One kind of the deposits is multiplied by $m$. Without a flat monthly fee, and with one tax at the end, each of its
lots is then $m$ times itself, so all of them together sell for $m$ times as much and gain $m$ times as much:

$$
\begin{aligned}
\text{net}(m) &= \text{stay} + m \cdot \text{sells} - \text{rate}_{\text{gains}} \cdot \max(\text{gain}_{\text{stay}} + m \cdot \text{gain},\ 0) \\[4pt]
m^* &= \frac{\text{goal} - \text{net}(0)}{\text{net}(1) - \text{net}(0)}
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $m$ | what one kind of the deposits is multiplied by: 1 is the plan as typed, 0 is none of them | 0 or more |
| $\text{stay}$, $\text{gain}_{\text{stay}}$ | what the other deposits sell for after the commission, and their taxed gain | ₪ |
| $\text{sells}$, $\text{gain}$ | the same of the deposits that are multiplied, as typed | ₪ |
| $\text{rate}_{\text{gains}}$ | the tax on a capital gain | 25 % |
| $\text{goal}$ | the net amount wanted | ₪ of the first deposit's day |
| $m^*$ | the multiple that ends at the goal, when the plan's whole gain does not change its sign on the way | 0 or more |

A flat fee, the tax by year and the deposit rules bend that line, so $m^*$ only says where to look. The plan is run
again at multiples around it and further up, and the crossing is halved down to half an agora, as the breakevens of
Compare are ([what the answer depends on](learn:what-the-answer-depends-on)).

### The return

Every asset is replaced by one that grows at the same constant rate, with no dividends. Its weight, its kind and the
index its cost is linked to stay. The rate at which the net value equals the goal is found by bisection.

### The first day

$$
\text{first} = \min \{\, t : \text{net if sold on day } t \ \ge\ \text{goal} \,\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $t$ | a day of the plan, after the first deposit | a date |
| $\text{first}$ | the first day that reaches the goal; none when no day does | a date |

Prices fall too, so this is not a crossing that can be halved: every month date is checked in order, and then every
day of the month before the first one that reaches it.

## Worked example

₪100,000 on 1 January 2020 and ₪1,000 on the first of every month for ten years, on an asset that grows 6 % a year.
The gain is taxed 25 %, there are no fees and no inflation. The plan ends on 1 January 2030.

| What is sold | Net |
|---|---|
| The one-off sum alone | ₪159,324 |
| The recurring deposits alone | ₪152,463 |
| The plan | ₪311,788 |

For a goal of ₪400,000:
- **The recurring deposits:** $(400{,}000 - 159{,}324) / 152{,}463 = 1.579$, so **₪1,579** a month.
- **The one-off sum:** $(400{,}000 - 152{,}463) / 159{,}324 = 1.554$, so **₪155,367**.
- **The return:** **9.97 %** a year with the deposits as typed.
- **The day:** never by the end. For ₪250,000 it is **19 July 2027**.

## How to read it

- **"None needed"** means the rest of the plan reaches the goal without those deposits.
- **"Not reached"** names the highest value that was tried.
- **Two values or more** ("₪450.00 or ₪1,800.00") mean the plan passes the goal, falls below it and passes it again
  as the amount grows. The card says on which stretches it is reached.
- **The return is not a forecast.** Compare it with what you believe the mix can do.
- **"By the end it is back at"** under the day means the plan was worth more on that day than on its last one.

## Where it comes from

A lot's taxed gain is never more than what it sells for, since its cost is not negative. So one more shekel of a
deposit always adds something after tax: $\text{net}(m)$ rises, and with one bend at most it meets the goal once.
The same holds for the return: a lot sells for more and its cost does not move. This is why bisection finds the answer,
and why a second answer can only come from a fee, a tax year or a rule.

The return with no tax and no fees is the [XIRR](learn:xirr) of the deposits and the goal.

## Limits

- **It is about the past you chose.** The deposits and the day come from the mix's own prices in the plan's dates;
  another period gives other answers. The return card alone does not use them.
- **Between two month dates** a goal that is reached and lost again is not seen.
- **A deposit made when the market is closed** counts from the next trading day.
- **Buy the dip has no constant return:** its deposits wait for the mix's own falls.
- One thing changes at a time. Fees, taxes and inflation are the plan's.
