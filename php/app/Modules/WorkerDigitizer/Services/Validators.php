<?php

namespace App\Modules\WorkerDigitizer\Services;

/**
 * Port of legacy-python/core/validators.py (and the python-stdnum rules it relies on).
 * Each validator returns [bool ok, string normalised]. Parity is proven by tests/Unit/ValidatorParityTest.
 */
class Validators
{
    private const DIGIT_MAP = ['O' => '0', 'o' => '0', 'l' => '1', 'I' => '1', '|' => '1', 'S' => '5', 'B' => '8', 'Z' => '2'];

    // Python's int() and stdnum accept more digit scripts than PHP; these two are the ones Indian input can contain.
    private const FULLWIDTH = ['０' => '0', '１' => '1', '２' => '2', '３' => '3', '４' => '4', '５' => '5', '６' => '6', '７' => '7', '８' => '8', '９' => '9'];

    private const DEVANAGARI = ['०' => '0', '१' => '1', '२' => '2', '३' => '3', '४' => '4', '५' => '5', '६' => '6', '७' => '7', '८' => '8', '९' => '9'];

    private const VERHOEFF_D = ['0123456789', '1234067895', '2340178956', '3401289567', '4012395678', '5987604321', '6598710432', '7659821043', '8765932104', '9876543210'];

    private const VERHOEFF_P = ['0123456789', '1576283094', '5803796142', '8916043527', '9453126870', '4286573901', '2793806415', '7046913258'];

    private const PAN_HOLDER_TYPES = 'ABCFGHLJPTK';

    public static function toDigits(?string $value): string
    {
        return preg_replace('/\D/u', '', strtr((string) $value, self::DIGIT_MAP));
    }

    public static function aadhaar(?string $value): array
    {
        $d = self::toDigits($value);
        $n = strtr($d, self::FULLWIDTH);
        $ok = preg_match('/^[2-9][0-9]{11}$/D', $n) === 1 && $n !== strrev($n) && self::verhoeff($n) === 0;

        return [$ok, $d];
    }

    private static function verhoeff(string $digits): int
    {
        $check = 0;
        foreach (str_split(strrev($digits)) as $i => $n) {
            $check = (int) self::VERHOEFF_D[$check][(int) self::VERHOEFF_P[$i % 8][(int) $n]];
        }

        return $check;
    }

    private static function upperNoSpace(?string $value): string
    {
        return preg_replace('/\s/u', '', mb_strtoupper((string) $value));
    }

    public static function pan(?string $value): array
    {
        $v = self::upperNoSpace($value);
        $ok = preg_match('/^[A-Z]{5}[0-9]{4}[A-Z]$/D', $v) === 1
            && str_contains(self::PAN_HOLDER_TYPES, $v[3])
            && substr($v, 5, 4) !== '0000';

        return [$ok, $v];
    }

    public static function ifsc(?string $value): array
    {
        $v = self::upperNoSpace($value);

        return [preg_match('/^[A-Z]{4}0[A-Z0-9]{6}$/D', $v) === 1, $v];
    }

    public static function account(?string $value): array
    {
        $d = preg_replace('/\D/u', '', (string) $value);
        $length = mb_strlen($d);

        return [$length >= 9 && $length <= 18, $d];
    }

    public static function mobile(?string $value): array
    {
        $d = self::toDigits($value);
        if (mb_strlen($d) === 12 && str_starts_with($d, '91')) {
            $d = mb_substr($d, 2);
        }

        return [preg_match('/^[6-9]\d{9}$/Du', $d) === 1, $d];
    }

    public static function number(?string $value): array
    {
        $d = self::toDigits($value);

        return [$d !== '', $d];
    }

    private static function strip(string $value): string
    {
        return preg_replace('/^\s+|\s+$/u', '', $value);
    }

    /** dd/mm/yyyy with any separator. Returns [ok, 'dd/mm/yyyy']. */
    public static function date(?string $value): array
    {
        $t = strtr((string) $value, self::DIGIT_MAP);
        if (! preg_match('/(\d{1,2})\D+(\d{1,2})\D+(\d{4}|\d{2})\b/u', $t, $m)
            && ! preg_match('/^\s*(\d{2})(\d{2})(\d{4})\s*$/Du', $t, $m)) {
            return [false, self::strip((string) $value)];
        }
        [$d, $mo, $y] = array_map(fn ($g) => (int) strtr($g, self::DEVANAGARI + self::FULLWIDTH), array_slice($m, 1, 3));
        if ($y < 100) {
            $y += $y < 30 ? 2000 : 1900;
        }
        if (! checkdate($mo, $d, $y)) {
            return [false, self::strip((string) $value)];
        }

        return [true, sprintf('%02d/%02d/%d', $d, $mo, $y)];
    }

    /** The parsed date at midnight, or null. */
    public static function toDate(?string $value): ?\DateTimeImmutable
    {
        [$ok, $v] = self::date($value);
        if (! $ok) {
            return null;
        }
        [$d, $m, $y] = array_map('intval', explode('/', $v));

        return (new \DateTimeImmutable('today'))->setDate($y, $m, $d);
    }

    public static function ageYears(?string $dob, ?\DateTimeInterface $today = null): ?int
    {
        $d = self::toDate($dob);
        if (! $d) {
            return null;
        }
        $today ??= new \DateTimeImmutable('today');

        return (int) $today->format('Y') - (int) $d->format('Y') - ($today->format('md') < $d->format('md') ? 1 : 0);
    }

    public static function name(?string $value): array
    {
        $v = self::strip(preg_replace('/\s+/u', ' ', (string) $value));

        return [mb_strlen($v) >= 2 && ! preg_match('/\d/u', $v), $v];
    }

    /** Port of core/employment.py: Left wins once the End date is reached. */
    public static function effectiveRemark(?string $remark, ?string $endDate, ?\DateTimeInterface $today = null): string
    {
        $end = self::toDate($endDate);
        $today ??= new \DateTimeImmutable('today');
        if ($end && $end->format('Y-m-d') <= $today->format('Y-m-d')) {
            return 'Left';
        }

        return in_array($remark, ['Working', 'On Leave', 'Left'], true) ? $remark : 'Working';
    }
}
