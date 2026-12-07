<?php
/**
 * Raw SQL fragments.
 *
 * The query helper cannot express every database expression through its data
 * structures, so callers may provide a "raw" fragment which is emitted verbatim.
 */
declare(strict_types=1);

namespace Studio\Query;

final class RawExpression
{
    private string $sql;

    public function __construct(string $sql)
    {
        $this->sql = $sql;
    }

    public function sql(): string
    {
        return $this->sql;
    }
}
