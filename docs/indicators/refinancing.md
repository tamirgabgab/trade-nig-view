# Refinancing a mortgage

A bank offers you a new loan in place of the old one, at a lower rate. Leaving the old one has a fee, and the fee is made to
take what the lower rate gives. This page shows how much is left, and from which rate it is worth it.

## What it answers

*"Rates fell since I took the mortgage. How much do I gain by replacing it, after the bank's fee, and how good must the
offer be?"*

The **Refinance** mode of the Planner's [Mortgage](learn:guide-planner#refinance) tab computes it for each track. The fee
itself is built step by step in [Repay a mortgage early, or invest](learn:repay-or-invest).

## Formula

### The gain

Put both loans side by side: the payments you would have made, and the new ones. A shekel next year is worth less than one
today, so each month is brought to today's value by one price of money, the average rate of new mortgages:

$$
G = \sum_{k} \frac{o_k - w_k}{(1 + A)^k} - c
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $G$ | what refinancing gains, in the value of the day | ₪ |
| $o_k$ | month $k$'s payment on the old loan | ₪ |
| $w_k$ | month $k$'s payment on the new loan | ₪ |
| $A$ | the average rate of new mortgages for the time the old loan has left, for a month | 0.2 % to 0.6 % |
| $c$ | the bank's fee and every other cost: an appraiser, opening a file, the registration | ₪ |

On a CPI-linked track $A$ is a real rate, and the payments are taken without the rise of prices.

### Where it comes from

Add and take away the debt $B$, and the gain falls into parts:

$$
G = \underbrace{\sum_k \frac{o_k}{(1 + A)^k} - B}_{\text{your rate against the average}} + \underbrace{B - \sum_k \frac{w_k}{(1 + A)^k}}_{\text{the average against the offer}} - c
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $B$ | what is owed on the day, which the new loan pays back | ₪ |

For a fixed rate the first part is the fee's own discounting $F$. The bank takes it back, less the reduction $d$ (20 % after
three years, 30 % after five). At an offer equal to the average the second part is 0, and what is left is

$$
G = d\,F - 60
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $F$ | the fee's discounting: what the bank loses because the average rate fell | ₪ |
| $d$ | the part of it that the law lets off | 0, 0.2 or 0.3 |

**So a fall of the rates alone gives a fixed loan only the reduction.** The rest has to come from an offer below the average.

### From which rate it pays

$$
q^{*}:\ G(q^{*}) = 0
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $q^{*}$ | the new loan's rate at which nothing is gained; the screen's **Pays below** | per year |

A higher rate means higher payments, so $G$ falls as the offer rises and there is one such rate.

## Worked example

The loan of [the other page](learn:repay-or-invest#worked-example): the last three payments of a loan taken five years ago at
1 % a month, ₪300,000 left, ₪102,006.63 a month. New mortgages cost 0.5 % a month.

**1. The old payments, today.** $102{,}006.63 \times 2.970248 =$ ₪302,985.01. That is ₪2,985.01 above the debt: $F$.

**2. The fee.** $60 + 2{,}985.01 - 30\,\% \times 2{,}985.01 =$ **₪2,149.51**.

**3. Four offers.** The new payments are brought to today at the same 0.5 %:

| The offer, a month | New payment | From the fall of the average | From the offer | The fee | **Gained** |
|---|---|---|---|---|---|
| 0.6 % | ₪101,202.39 | ₪2,985.01 | −₪596.22 | −₪2,149.51 | **₪239.29** |
| 0.5 %, the average | ₪101,001.66 | ₪2,985.01 | ₪0.00 | −₪2,149.51 | **₪835.50** |
| 0.4 % | ₪100,801.06 | ₪2,985.01 | ₪595.83 | −₪2,149.51 | **₪1,431.33** |
| 0.3 % | ₪100,600.60 | ₪2,985.01 | ₪1,191.26 | −₪2,149.51 | **₪2,026.76** |

At the average the gain is the reduction less ₪60: $895.50 - 60 =$ ₪835.50. The payment fell by ₪1,004.97 a month, ₪3,014.91
in all, and most of it went to the bank.

**4. From which rate.** It pays below **0.640 %** a month. That is above the average, thanks to the reduction, and far below
your own 1 %.

**A loan of a real size.** ₪333,000 left for 20 years at a fixed 4.80 %, taken four years ago, when new mortgages cost
4.00 % (published as 4.07 %). The fee is ₪18,954:

| New rate | Payment falls by | **Gained** | The fee is back after |
|---|---|---|---|
| 4.25 % | ₪98.98 | **−₪2,620** | never |
| 4.00 % | ₪143.11 | **₪4,663** | 176 months |
| 3.80 % | ₪178.03 | **₪10,426** | 132 months |
| 3.50 % | ₪229.76 | **₪18,962** | 97 months |

It pays below 4.16 %. The months count payments in the value of the day. Plain division, ₪18,954 by ₪229.76, would say 83
months for the last row, and leave out what the money is worth later.

## How to read it

- **Compare the offer with the average, not with your old rate.** The distance from your old rate is mostly the bank's. The
  distance below the average is yours.
- **A lower payment is not a gain.** A longer loan has a smaller payment and may cost more. The gain counts every payment of
  both loans.
- **Each track by itself.** One may gain while another loses, and you can refinance one and leave the rest.
- **When to wait.** The reduction grows on the day the loan is three and five years old, and on the day a variable rate is
  set again the fee is ₪60. **Now, or later** shows what waiting gives, if the rates stay.
- **Prime** has no discounting, so any offer with a smaller spread gains from the first month, less ₪60 and the other costs.

## Where it comes from

**Why the average rate is the price of money.** It is the rate the law values the bank's loss by. With the same one on both
sides, the fee and the gain are measured alike, and the first part of the gain cancels against the fee.

**Why the reduction is all that is left.** At the average rate $A$ a new loan of $B$ has payments that are worth exactly
$B$. So the gain is $F - (60 + F - dF) = dF - 60$.

**When it is more than that.** If the average was below your rate already on the day you took the loan, the fee is counted from that
lower average, and the difference stays with you. A variable rate's fee counts only until it is set again, while the payments
after that day are counted too.

**The fee** is the Banking Order (Early Repayment of a Housing Loan), 2002, as amended in 2014:
[its text at the Bank of Israel](https://boi.org.il/media/qy5cow0l/116.pdf).

## Limits

- **The fee is an estimate** of the most the law allows. Ask the bank for its statement before you sign: that one decides.
- **After a variable rate is set again** nobody knows what it will be. The gain counts those months as if no rate moves, so it
  may look better than it will be.
- **Another kind of loan** (a fixed rate for prime, a linked one for an unlinked one) is compared by the Bank of Israel's rate and
  the rise of prices that you assume. Its answer is as good as they are.
- **Tracks are counted apart**, ₪60 each, and a track whose rate is below the average does not lower another's fee.
- **The other costs are yours to type.** They start at ₪0, and a small gain may be less than them.

## Exercise

You have the loan of the example. New mortgages now cost 0.6 % a month, and a bank offers 0.5 %. What is the fee, what is
gained, and how much of it is due to the offer being below the average?

## Answers

The old payments are worth $102{,}006.63 \times 2.964357 =$ ₪302,384.06 today, so $F =$ ₪2,384.06 and the fee is
$60 + 0.7 \times 2{,}384.06 =$ **₪1,728.84**. The new payment is ₪101,001.66, worth ₪299,404.96. The gain is
$302{,}384.06 - 299{,}404.96 - 1{,}728.84 =$ **₪1,250.25**. At the average it would have been
$0.3 \times 2{,}384.06 - 60 =$ ₪655.22, so **₪595.04** come from the offer.
