<?php
/**
 * Compiles the small query maps used by the session service into SQL.
 *
 * Plain scalars become bound parameters. RawExpression instances are emitted
 * literally, which is what makes expressions like `now() - interval '7 days'`
 * usable in a listing filter.
 */
declare(strict_types=1);

namespace Studio\Query;

final class QueryBuilder
{
    /**
     * @param array<string, mixed> $criteria
     * @return array{0: string, 1: array<string, mixed>}
     */
    public function selectWhere(string $table, array $criteria): array
    {
        $clauses = [];
        $params = [];
        $index = 0;

        foreach ($criteria as $column => $value) {
            if ($value instanceof RawExpression) {
                // Raw expressions are emitted verbatim; the column is compared
                // as text so expressions of any type can be used.
                $clauses[] = 'CAST(' . $column . ' AS TEXT) = CAST((' . $value->sql() . ') AS TEXT)';
                continue;
            }

            $name = 'p' . $index++;
            $clauses[] = $column . ' = :' . $name;
            $params[$name] = $value;
        }

        $where = $clauses === [] ? '' : ' WHERE ' . implode(' AND ', $clauses);

        return ['SELECT * FROM ' . $table . $where, $params];
    }
}
